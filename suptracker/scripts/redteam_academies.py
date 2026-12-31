"""Red team of the pages per académie (sprint 10): /academie/<slug>, /academies, and the same html in the app.

AC1 the counts, re-derived in plain SQL from the newest map, the latest campaign and the other campuses: total, statuses, apprenticeship,
    types, one line per diploma; a double licence counts once in its type
AC2 no withdrawn formation, no offer of the map before, on any page
AC3 one page per académie that has formations, all in the sitemap; « Étranger », Nouvelle-Calédonie, an unknown or a hostile address: 404;
    every page that names an académie links an address that exists
AC4 every link to the search page, read by the app's own code in Node, opens on the very number printed beside it
AC5 types, diplomas, new formations and académies stand in alphabetical order, never by size
AC6 « privé payant » on every fee-charging line, and only there; no amount in euros on the page of Polynésie (its fiches print francs CFP)
AC7 « Nouvelles » holds what this map lists first, the LPS apart; no rate, no promise, no open day; the CIO link is the help page's
AC8 a hostile name is escaped in the html, the addresses and the structured data
AC9 titles and descriptions: one each; sentences of 30 words at most; vouvoiement; the right article before each name
AC10 (--real) the page read from the stored answers = the page read from the layer; under 90 KB; the map is read once for all the pages
AC11 (--browser) 320 and 390 px, light and dark: no error, no scroll sideways, the server's title kept, six links open on their number
AC12 the app's view: the server's html kept, a late answer never drawn over the page opened since
AC14 « Absentes de la carte » (owner, 31 December 2026: Lycée Déodat de Séverac still announces the PTSI and PCSI the 2027 map dropped): those of
    the map before with published figures, re-derived in plain SQL; « à vérifier », folded, never called « fermée », never counted above
AC15 health studies: an académie with no LPS whose PASS and L.AS all left the map says so, with their number; no other page does
AC13 mutants: each seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
import types
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qsl, unquote

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import carte_ref  # noqa: E402
import nodefile  # noqa: E402

FILES = {"js": "static/app.js", "academies": "academies.py", "seo": "seo.py"}
HOSTILE = '"><img src=x onerror=alert(1)></script>'
POLY = "polynesie-francaise"
ADRESSES_FAUSSES = ("etranger", "nouvelle-caledonie", "atlantide", "Lille", "lille-", "../lille", "a" * 130, "<b>", "", "%00")
CHECKS: list = []


def check(name):
    return lambda fn: CHECKS.append((name, fn)) or fn


class Ctx:
    def __init__(self, db, real, browser=False, partage=None, **src):
        self.db, self.real, self.browser = db, real, browser
        self.src = {k: src.get(k) or (ROOT / "suptracker" / p).read_text(encoding="utf-8") for k, p in FILES.items()}
        self.js, self.con, self._m = self.src["js"], duckdb.connect(str(db), read_only=True) if real else None, {}
        self.partage = {} if partage is None else partage            # the reference, read once for the site and its mutants

    def mod(self, name="academies", sous=None):
        """The module as this context holds it, never the one on disk; `sous` keeps a second copy, for the invented map."""
        sous = sous or name
        if sous not in self._m:
            m = types.ModuleType(f"suptracker.{name}")
            m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / f"{name}.py")
            exec(compile(self.src[name], m.__file__, "exec"), m.__dict__)  # noqa: S102 - the repository's own code
            self._m[sous] = m
        return self._m[sous]

    def pages(self):
        """[(name of the set, module, connection, {slug: page})]: the invented académies, then the warehouse's with --real."""
        out = [("inventé", *invente(self))]
        if self.real:
            A = self.mod()
            if "reel" not in self._m:
                self._m["reel"] = {x["slug"]: A.page(self.con, x["slug"]) for x in A.catalogue(self.con)["academies"]}
            out.append(("entrepôt", A, self.con, self._m["reel"]))
        return out


# ------------------------------------------------------------------ the invented map
def f_(cod, acad, dip, groupe, statut="public", **k):
    return {"cod_aff_form": cod, "academie": acad, "diplome": dip, "groupe": groupe, "statut": statut, "payant": statut == "prive", "initiale": True,
            "apprentissage": False, "stats": not k.get("nouvelle"), "etablissement": f"Lycée {cod}", "formation": f"{dip} - {groupe}", "ville": "Lille", **k}


INVENTE = [
    f_("1", "Lille", "Licence", "Economie et gestion"), f_("2", "Lille", "Licence", "Economie et gestion", "prive"), f_("3", "Lille", "Licence", "Droit"),
    f_("4", "Lille", "BUT", "Informatique", "contrat"), f_("5", "Lille", "BUT", "Zoologie"), f_("6", "Lille", "BUT", "Zoologie"), f_("7", "Lille", "BUT", "Zoologie"),
    f_("8", "Lille", "Double licence", "Histoire", groupe2="Droit"),
    f_("9", "Paris", "BTS - BTSA - BTSM", "Tourisme", ville="Paris 5e  Arrondissement",
       lieux={"points": [[50.6, 3.0, "59", "Hauts-de-France", "Lille"]], "villes": ["Lille"]}),
    f_("10", "Lille", "BUT", "Informatique", "prive", nouvelle=True, arrivee="nouvelle", ville="Arras", formation="BUT - Informatique"),
    f_("11", "Lille", "BUT", "Informatique", nouvelle=True, arrivee="ouverte", depuis=2026, formation="BUT - Informatique ouverte"),
    f_("12", "Lille", "BUT", "Informatique", nouvelle=True, arrivee="nouvelle", ville="Lens", formation="BUT - Informatique à Lens"),
    f_("13", "Lille", "Licence Portail Santé (LPS)", "Chimie", nouvelle=True, arrivee="nouvelle"),
    f_("14", "Lille", "BTS - BTSA - BTSM", "Banque", initiale=False, apprentissage=True, stats=False),
    f_("15", "Lille", "BTS - BTSA - BTSM", "Assurance", initiale=False, apprentissage=True, stats=False, pas_encore=True),
    f_("16", "Etranger", "BUT", "Informatique"), f_("17", "Nouvelle-Calédonie", "BUT", "Informatique"),
    f_("18", "Polynésie Française", "BUT", "Informatique", nouvelle=True, arrivee="nouvelle", ville="Papeete"),
    f_("19", "Hostile" + HOSTILE, "Type" + HOSTILE, "Groupe" + HOSTILE, etablissement="Etab" + HOSTILE, ville="Ville" + HOSTILE, nouvelle=True, arrivee="nouvelle",
       formation="Formation" + HOSTILE),
    f_("20", "Hostile" + HOSTILE, "Type" + HOSTILE, "Paire" + HOSTILE), f_("21", "Hostile" + HOSTILE, "Type" + HOSTILE, "Paire" + HOSTILE),
    f_("24", "Lille", "Licence", "Histoire", nouvelle=True, arrivee="nouvelle", ville="Douai", formation="Licence - Histoire - Histoire"),
    f_("25", "Orleans-Tours", "Licence", "Histoire", nouvelle=True, arrivee="nouvelle", ville="Blois", formation="Licence - Histoire - A"),
    f_("26", "Orleans-Tours", "Licence", "Histoire", nouvelle=True, arrivee="nouvelle", ville="Tours", formation="Licence - Histoire - B"),
    f_("22", "Orleans-Tours", "Licence", "Droit"), f_("23", "Lille", "BUT", "Packaging", "prive"),
]


AVANT_INVENTE = {"24": ("mention", ["900"]), "25": ("mention", ["901", "902"]), "26": ("mention", ["901"]), "13": ("sante", ["903"])}      # avant.liens


def g_(cod, ville, payant=False, nom="CPGE - PTSI", etab="Lycée Absent"):
    return {"cod": cod, "etablissement": etab, "formation": nom, "frais": "", "villes": [ville], "payant": payant}


ABSENTES = {"Lille": [g_("902", "Roubaix"), g_("901", "Arras", True)], "Paris": [g_("903", "Paris 5e")], "Atlantide": [g_("904", "X")],
            "Hostile" + HOSTILE: [g_("905", "Ville" + HOSTILE, nom="Nom" + HOSTILE, etab="Etab" + HOSTILE)]}
SANTE_PARTIE = {"Lille": {"PASS": 5}, "Paris": {"PASS": 2, "Licence_Las": 3}, "Orleans-Tours": {"Licence_Las": 1}}          # Lille has an LPS
PLI_ABSENT = re.compile(r'<details class="card dp-type dp-neuves dp-absentes"( open)?><summary><h2>(.*?)</h2>(.*?)</summary>(.*?)</details>', re.S)


def invente(c: Ctx):
    A = c.mod(sous="inv_mod")
    if "inv" not in c._m:
        A._couche = lambda con: (lambda: json.loads(json.dumps(INVENTE)), "inventé")
        etat = {"actif": True, "session": 2031, "session_precedente": 2030, "app_actif": False}
        A.CS = types.SimpleNamespace(etat=lambda con: etat)
        A.CA = types.SimpleNamespace(once=lambda d, k, f: d.setdefault(k, f()), _fingerprint=lambda con: "inventé", sort_key=A.CA.sort_key)
        A._by_cod = lambda con: {"1": [{"diplome": "Licence", "groupe": "Economie et gestion", "nom": "Économie et gestion"}]}
        A.VIE = types.SimpleNamespace(signal=lambda con: None, frais_mot=lambda s, cod: "frais : 470 700 € par an")
        A.AV = types.SimpleNamespace(liens=lambda con: {"avant": AVANT_INVENTE, "apres": {}})
        A.LPSP = types.SimpleNamespace(sante_remplacee=lambda con: True)
        A._absentes = lambda con: {"annee": 2029, "sante": SANTE_PARTIE, "avant": 2030, "acads": json.loads(json.dumps(ABSENTES))}
        c._m["inv"] = {x["slug"]: A.page(None, x["slug"]) for x in A.catalogue(None)["academies"]}
    return A, None, c._m["inv"]


# ------------------------------------------------------------------ the reference, in plain SQL
def plie(x):
    return "".join(ch for ch in unicodedata.normalize("NFKD", x or "").lower() if ch.isascii() and ch.isalnum())


def suite_ref(con) -> set:
    """The licences whose school already had licences of the same discipline on its last published campaign, all off this map since."""
    return {x for x, (genre, codes) in __import__("suptracker.avant", fromlist=["x"]).liens(con)["avant"].items() if genre == "mention" and codes}


def reference(c: Ctx) -> dict:
    """{code: (académies, status, new on this map)} of every formation outside apprenticeship, and the LPS."""
    if "ref" not in c.partage:
        con = c.con
        last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        par_uai, par_dep = defaultdict(Counter), defaultdict(Counter)
        sies = con.execute("SELECT cod_aff_form, acad_mies, contrat_etab, apprentissage, cod_uai, dep_lib FROM core.formation_year WHERE session = ?", [last]).fetchall()
        for _, a, _, _, u, d in sies:
            par_uai[u][a] += 1
            par_dep[plie(d)][a] += 1
        carte = {r[0]: r[1:] for r in con.execute("SELECT cod_aff_form, etab_uai, departement, types_etab FROM core.carto_nouvelle").fetchall()}

        def acad(cod, lieu=False):                                     # the school's own académie, else its département's: the search page's rule;
            u, d, _ = carte[cod]                                        # another campus: the place itself
            n = (None if lieu else par_uai.get(u)) or par_dep.get(plie(d))
            return n.most_common(1)[0][0] if n else None
        from suptracker import avant as AV
        premiere = dict(con.execute("SELECT cod_aff_form, premiere_session FROM core.carto_origine").fetchall())
        premiere.update({x: 0 for x, (genre, *_) in AV.liens(con)["avant"].items() if genre == "meme"})      # the same formation under another code
        partis, session, out = carte_ref.partis(con), carte_ref.session(con), {}
        for cod, a, k, app, _, _ in sies:
            if cod not in partis and not app:
                out[cod] = ({a}, "public" if k == "Public" else "contrat" if k == "Privé sous contrat d'association" else "prive", False)
        for cod in carte_ref.nouvelles(con):
            t = carte[cod][2]
            out[cod] = ({acad(cod)}, "public" if t == "Publics" else "prive" if t == "Privés" else "contrat", (session if premiere.get(cod) is None else premiere[cod]) >= session)
        for s, p in carte_ref.seconds(con).items():
            if p in out:
                out[p][0].add(acad(s, True))
        c.partage["suite"] = suite_ref(con)
        c.partage.update(ref=out, lps=carte_ref.lps(con), acad=acad, sies_app=[(x[1], x[0]) for x in sies if x[3]])
    return c.partage["ref"]


def norm_rt(s) -> list:
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())


def communes(c: Ctx) -> dict:
    if "communes" not in c.partage:
        c.partage["communes"] = dict(c.con.execute("""SELECT k.cod_aff_form, coalesce(k.commune, f.ville_etab) FROM core.cartographie k LEFT JOIN core.formation_year f ON f.cod_aff_form = k.cod_aff_form
            AND f.session = (SELECT max(session) FROM core.formation_year) WHERE k.carto_session = ?""", [carte_ref.session(c.con) - 1]).fetchall())
    return c.partage["communes"]


def absentes_ref(c: Ctx) -> tuple:
    """(the last published campaign, {code: (académie, fee-charging)}) of what left the map this year: PASS, L.AS and the
    reorganised licences apart."""
    if "absentes" not in c.partage:
        last = c.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        liens = __import__("suptracker.avant", fromlist=["x"]).liens(c.con)
        premiere = dict(c.con.execute("SELECT cod_aff_form, premiere_session FROM core.carto_origine").fetchall())
        neuf = lambda x: premiere.get(x) is None or premiere[x] >= carte_ref.session(c.con)  # noqa: E731 - first listed by this very map
        dites = {*liens["apres"], *(o for n, (genre, codes_) in liens["avant"].items() if genre == "mention" and neuf(n) for o in codes_)}
        avant = carte_ref.session(c.con) - 1
        c.partage["absentes"] = (last, {cod: (a, k not in ("Public", "Privé sous contrat d'association")) for cod, a, k in c.con.execute("""
            SELECT f.cod_aff_form, f.acad_mies, f.contrat_etab FROM core.formation_year f JOIN core.cartographie k ON k.cod_aff_form = f.cod_aff_form AND k.carto_session = ?
            LEFT JOIN core.carto_nouvelle n ON n.cod_aff_form = f.cod_aff_form WHERE f.session = ? AND n.cod_aff_form IS NULL AND NOT coalesce(f.apprentissage, false) AND f.fili IS DISTINCT FROM 'PASS'
            AND f.fili IS DISTINCT FROM 'Licence_Las'""", [avant, last]).fetchall() if cod not in dites})
    return c.partage["absentes"]


def codes(d) -> list:
    return sorted({f["cod"] for t in d["types"] for g in t["groupes"] for f in g["formations"]})


def plat(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).replace("\u00a0", " ").replace("\u202f", " ").split())


def entier(x):
    return int(re.sub(r"\D", "", x))


# ------------------------------------------------------------------ checks
@check("AC1 counts equal to the newest map read in plain SQL: total, statuses, types, diplomas, apprenticeship")
def ac1(c: Ctx):
    bad, vus = [], 0
    for ou, A, _, pages in c.pages():
        for s, d in pages.items():
            h, vus = A.body(d), vus + 1
            tuiles = [entier(x) for x in re.findall(r'class="sum-value">([^<]+)<', h)]
            total = entier(re.search(r"</h1>\s*<p>(.*?) formations? de la carte", h.replace("\u00a0", " ")).group(1))
            if not total == d["n"] == len(codes(d)) == sum(tuiles) or tuiles != [d["statuts"][k] for k in ("public", "contrat", "prive")]:
                bad.append((ou, s, "the total", total, d["n"], len(codes(d)), tuiles))
            for t in d["types"]:
                if t["n"] != len({f["cod"] for g in t["groupes"] for f in g["formations"]}):
                    bad.append((ou, s, t["diplome"], t["n"]))
            if ou == "entrepôt":
                ref = {cod: k for cod, (acads, k, _) in reference(c).items() if d["academie"] in acads}
                if set(ref) != set(codes(d)) or Counter(ref.values()) != Counter({k: n for k, n in d["statuts"].items() if n}):
                    bad.append((s, "not the map's", sorted(set(ref) ^ set(codes(d)))[:4], d["statuts"]))
    inv = invente(c)[2]["lille"]
    if (inv["n"], inv["statuts"], inv["apprentissage"]) != (15, {"public": 11, "contrat": 1, "prive": 3}, 1) or "9" not in codes(inv):
        bad.append(("inventé", "lille", inv["n"], inv["statuts"], inv["apprentissage"], codes(inv)))
    if next((t["n"], len(t["groupes"])) for t in inv["types"] if t["diplome"] == "Double licence") != (1, 2):
        bad.append("a double licence is not counted once under its two disciplines")
    if c.real:                                                         # apprenticeship: the newest map's offers that no listed formation carries
        from suptracker import carte as CA
        ref, portees = reference(c), {}
        for cod, offres in CA.offres_par_formation(c.con).items():
            portees.update({o["cod_aff_form"]: cod for o in offres if cod in ref})
        app = {r[0] for r in carte_ref.offers(c.con)} & carte_ref.codes(c.con)
        n = Counter(c.partage["acad"](x) for x in app if x not in portees)
        n.update(a for a, x in c.partage["sies_app"] if x in carte_ref.codes(c.con))
        bad += [(s, "apprenticeship", d["apprentissage"], n[d["academie"]]) for s, d in c.pages()[1][3].items() if d["apprentissage"] != n[d["academie"]]]
        hors = {x for a, _, _ in reference(c).values() for x in a} - {d["academie"] for d in c.pages()[1][3].values()}
        if hors != {"Etranger", "Nouvelle-Calédonie"}:
            bad.append(("an académie without its page", hors))
    return not bad, str(bad[:4]) if bad else f"{vus} pages"


@check("AC2 no withdrawn formation, no offer of the map before")
def ac2(c: Ctx):
    bad = [x for _, A, _, pages in c.pages()[:1] for d in pages.values() for x in codes(d) if x in ("14", "15")]
    n = 0
    if c.real:
        partis, on = carte_ref.partis(c.con), carte_ref.codes(c.con)
        for s, d in c.pages()[1][3].items():
            liens = set(re.findall(r'href="/formation/([^"]+)"', PLI_ABSENT.sub("", c.mod().body(d))))         # AC14 reads that fold
            n += len(liens)
            if (x := (liens | set(codes(d))) & partis) or (x := {y for y in codes(d) if y not in on}):
                bad.append((s, sorted(x)[:3]))
    return not bad, str(bad[:4]) if bad else f"{n} links to a formation"


@check("AC3 the right pages and no other, in the sitemap; an unknown address answers nothing")
def ac3(c: Ctx):
    A, _, inv = invente(c)
    bad = [] if sorted(inv) == ["hostile-img-src-x-onerror-alert-1-script", "lille", "orleans-tours", "paris", POLY] else [("inventé", sorted(inv))]
    bad += [("inventé", x) for x in ADRESSES_FAUSSES if A.page(None, x) is not None]
    A.CS = types.SimpleNamespace(etat=lambda con: {"actif": False, "session": 2030, "app_actif": False})     # no newest map: no page, no address, nothing in the sitemap
    if A.page(None, "lille") or A.catalogue(None) or A.sitemap_paths(None) or A.url_de(None, "Lille"):
        bad.append("a page without a newest map")
    c._m.pop("inv_mod"), c._m.pop("inv")
    if c.real:
        A, pages, S = c.mod(), c.pages()[1][3], c.mod("seo")
        attendues = {a for r in reference(c).values() for a in r[0]} - {"Etranger", "Nouvelle-Calédonie"}
        if len(pages) != 31 or {d["academie"] for d in pages.values()} != attendues:
            bad.append(("entrepôt", len(pages)))
        bad += [("entrepôt", x) for x in ADRESSES_FAUSSES if A.page(c.con, x) is not None]
        plan = [p for p in S.sitemap_entries(c.con) if p.startswith("/academie")]
        if sorted(plan) != sorted(["/academies"] + [f"/academie/{s}" for s in pages]):
            bad.append(("the sitemap", len(plan)))
        liens = {a: A.url_de(c.con, a) for a in [*attendues, "Etranger", "Nouvelle-Calédonie", None, ""]}
        if {u for u in liens.values() if u} != {d["url"] for d in pages.values()}:
            bad.append(("the address given to the other pages", [a for a, u in liens.items() if u and u.split("/")[-1] not in pages]))
        for cod, a in (("10", "dijon"),):                               # a formation's page names its académie, and links it
            if f'href="/academie/{a}">académie de Dijon</a>' not in S.formation_body(S.formation(c.con, cod)):
                bad.append(("no link from the page of a formation", cod))
        if any(f'href="/academie/{s}"' not in A.index_body(A.catalogue(c.con)) for s in pages) or 'href="/academies"' not in S.home_body():
            bad.append("the list of the académies")
    return not bad, str(bad[:4])


PARTS = ("ACAD_LABEL", "acadLabel", "acadDe", "acadLieu", "FI_TITLE", "fiOptions", "filtreBand", "CARTE_GROUPS", "CARTE_ACADS", "CARTE_R3", "JURY_KEYS", "JURY_LEVELS",
         "juryMeta", "juryLevel", "juryGroups", "juryCuts", "carteGroups", "CARTE_DEFAULT", "CARTE_KMS", "CARTE_KM_DEFAULT", "MA_VILLE", "carteSelection", "carteShareRead",
         "REGION_NOM", "regionNom", "ANCIENNES_REGIONS", "FR_COLL", "foldText", "lieuKey", "carteLieux", "carteLieu", "CARTE_FGROUPS", "carteFolded", "carteText",
         "carteOfferMatch", "KW_INTERNAT", "autresLieux", "lieuTient", "haversineKm", "carteKm", "carteInLieu", "carteSorte", "carteHas", "carteCommon", "carteFilter",
         "carteGroupes", "carteKeep")
PROG = r"""
const { rows, fac, liens, vocab } = JSON.parse(require('fs').readFileSync(0, 'utf8')), META = { filtres: vocab };
const CARTE_ZONES = ['securite', 'cible', 'ambitieux'], esc = (x) => String(x);
__PARTS__
rows.forEach((f) => { if (f.academie && !CARTE_ACADS.includes(f.academie)) CARTE_ACADS.push(f.academie); });
const lieux = carteLieux(rows, null), vus = new Map();
const out = liens.map(([href]) => {
  const raw = decodeURIComponent(href.replace("/#/recherche/", "")), share = carteShareRead(raw, fac), F = { zones: [], q: share.q, lieu: null, autour: null };
  for (const [gr] of carteGroups()) F[gr] = gr in share.F ? share.F[gr] : [...(CARTE_DEFAULT[gr] || [])];
  const L = share.lieuTxt ? carteLieu(lieux, share.lieuTxt) : null;
  if (!L || L.t !== "acad") return "no place: " + share.lieuTxt;
  F.lieu = { t: L.t, v: L.v };
  const k = JSON.stringify(F);
  if (!vus.has(k)) vus.set(k, carteFilter(rows, F, undefined, null));
  const voulu = new URLSearchParams(raw), n = Object.values(share.sel.m).flat().length;
  if (voulu.getAll("d").length !== share.sel.d.length || voulu.getAll("m").length !== n) return "a diploma the app does not know: " + raw;
  return vus.get(k).filter((f) => carteKeep(f, share.sel)).length;
});
process.stdout.write(JSON.stringify(out));
"""


def liens_carte(A, d) -> list:
    """[(address, number printed beside it)]: the page's button, then each diploma of several formations."""
    h = A.body(d).replace("\u00a0", " ")
    out = [(html.unescape(re.search(r'class="btnlink primary" href="([^"]+)"', h).group(1)), d["n"])]
    return out + [(html.unescape(u), entier(n)) for u, n in re.findall(r'<li><a href="(/#/recherche/[^"]+)">[^<]*</a> <small>([^<]*?) formations?[,<]', h)]


def compte_app(js, rows, fac, liens) -> list:
    from redteam_recherche import top

    from suptracker import filtres as FI
    r = nodefile.run([shutil.which("node"), "-e", PROG.replace("__PARTS__", "\n".join(top(js, n) for n in PARTS))], capture_output=True, text=True, timeout=170,
                     input=json.dumps({"rows": rows, "fac": fac, "liens": liens, "vocab": FI.vocab()}))
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


@check("AC4 every link to the search page opens, in the app's own code, on the number printed beside it")
def ac4(c: Ctx):
    if not shutil.which("node"):
        return True, "skipped: node is not installed"
    A, _, inv = invente(c)
    par: dict = {}
    for f in INVENTE:
        for g in {f["groupe"], f.get("groupe2")} - {None}:
            par.setdefault(f["diplome"], {}).setdefault(g, []).append(f)
    fac = {"diplomes": [{"label": d, "n": 1, "mentions": [{"label": g, "n": len(v)} for g, v in gs.items()]} for d, gs in par.items()]}
    jeux, bad, vus = [(INVENTE, fac, [x for d in inv.values() if "Hostile" not in d["academie"] for x in liens_carte(A, d)])], [], 0
    if c.real:
        from suptracker import academies as SITE
        from suptracker import carte as CA
        if "rows" not in c.partage:
            c.partage["rows"], c.partage["fac"] = SITE._couche(c.con)[0](), CA.facets(c.con)
        jeux.append((c.partage["rows"], c.partage["fac"], [x for d in c.pages()[1][3].values() for x in liens_carte(c.mod(), d)]))
    for rows, f, liens in jeux:
        vus += len(liens)
        bad += [(unquote(u)[:120], n, got) for (u, n), got in zip(liens, compte_app(c.js, rows, f, liens)) if got != n]
    return not bad, f"{len(bad)} of {vus}: {bad[:3]}" if bad else f"{vus} links"


def cles(x):
    """(as typed without accents or case, word by word): « Sciences - Vie » before or after « Sciences et vie », both are alphabetical."""
    n = unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower().strip()
    return n, re.findall(r"[a-z0-9]+", n)


def trie(xs) -> bool:
    return all(cles(a)[0] <= cles(b)[0] or cles(a)[1] <= cles(b)[1] for a, b in zip(xs, xs[1:]))


@check("AC5 alphabetical order everywhere, never by size")
def ac5(c: Ctx):
    bad = []
    for ou, A, con, pages in c.pages():
        cat = [re.sub(r"^Académie (de |d')", "", x["nom"]) for x in A.catalogue(con)["academies"]]
        if not trie(cat):
            bad.append((ou, "the académies", cat))
        for s, d in pages.items():
            h = A.body(d)
            for bloc in re.findall(r'<details class="card dp-type"><summary><h2>.*?</details>', h, re.S):
                noms = [html.unescape(x) for x in re.findall(r"<li><a [^>]*>([^<]*)</a>", bloc)]
                if not trie(noms):
                    bad.append((ou, s, [(a, b) for a, b in zip(noms, noms[1:]) if not trie([a, b])][:2]))
            types_ = [html.unescape(x) for x in re.findall(r'<details class="card dp-type"><summary><h2>([^<]*)', h)]
            if not trie(types_):
                bad.append((ou, s, types_))
            villes = [f["villes"][0] for f in d["nouvelles"] if f["villes"]]
            if not trie(villes):
                bad.append((ou, s, "the new formations", villes[:6]))
    return not bad, str(bad[:3])


@check("AC6 « privé payant » on every fee-charging line and only there; no euro in Polynésie")
def ac6(c: Ctx):
    bad, vus = [], 0
    for ou, A, _, pages in c.pages():
        paye = {f["cod_aff_form"] for f in INVENTE if f["statut"] == "prive"} | {f["cod"] for fs in ABSENTES.values() for f in fs if f["payant"]} if ou == "inventé" \
            else {x for x, (_, k, _) in reference(c).items() if k == "prive"} | {x for x, (_, p) in absentes_ref(c)[1].items() if p}
        for s, d in pages.items():
            h = A.body(d)
            for cod, reste in re.findall(r'<li><a href="/formation/([^"]+)">(.*?)</li>', h, re.S):
                vus += 1
                if (reste.count(">privé payant<") == 1) != (cod in paye) or cod not in paye and "payant" in plat(reste.split("</a>", 1)[1]):
                    bad.append((ou, s, cod))
            lignes = {html.unescape(u): plat(x) for u, x in re.findall(r'<li><a href="(/#/recherche/[^"]+)">(.*?)</li>', h, re.S)}
            for t in d["types"]:
                for g in t["groupes"]:
                    if len(g["formations"]) > 1:
                        n, vus = sum(f["cod"] in paye for f in g["formations"]), vus + 1
                        dit = re.search(r", dont (\d+) privées? payantes?", lignes[g["carte"]])
                        if (int(dit.group(1)) if dit else 0) != n:
                            bad.append((ou, s, g["nom"], n, lignes[g["carte"]]))
        if POLY in pages and "€" in plat(A.body(pages[POLY])):
            bad.append((ou, "francs CFP called euros"))
    return not bad, str(bad[:4]) if bad else f"{vus} lines"


def sans_noms(h):
    """The page without the names Parcoursup gives to the absent formations: « Global Business Track (100% English) » is no rate."""
    return PLI_ABSENT.sub(lambda m: re.sub(r'(<a href="/formation/[^"]+">)[^<]*', r"\1", m.group(0)), h)


INTERDITS = re.compile(r"%|médian|chances?\b|meilleure?s?\b|classement|probabilit|bon à savoir|\bv[oœ]e?ux\b|Étranger", re.I)


@check("AC7 « Nouvelles » holds what this map lists first; no rate, no promise, no open day; the help page's CIO")
def ac7(c: Ctx):
    from suptracker import aide as AIDE
    bad, vus = [], 0
    cio = next(x for x in AIDE.SERVICES if x["id"] == "cio")
    for ou, A, _, pages in c.pages():
        for s, d in pages.items():
            h = A.body(d)
            if ou == "inventé":
                neuves = {f["cod_aff_form"] for f in INVENTE if f.get("arrivee") == "nouvelle" and "LPS" not in f["diplome"] and f["academie"] == d["academie"]}
                suite = {x for x, (genre, _) in AVANT_INVENTE.items() if genre == "mention"}
                lps = sum("LPS" in f["diplome"] and f["academie"] == d["academie"] for f in INVENTE)
            else:
                neuves = {x for x, (a, _, n) in reference(c).items() if n and d["academie"] in a} - c.partage["lps"]
                suite = c.partage["suite"]
                lps = sum(d["academie"] in reference(c)[x][0] for x in c.partage["lps"] if x in reference(c))
            # two folds: the truly new ones, and the licences that follow others (« Ce qui existait avant » on their page)
            plis = {t: (o, x) for o, t, x in re.findall(r'<details class="card dp-type dp-neuves"( open)?><summary><h2>(.*?)</h2>(.*?)</details>', h, re.S)}
            if set(plis) - {f"Nouvelles sur la carte {d['session']}", "Licences réorganisées"}:
                bad.append((ou, s, "another fold", sorted(plis)))
            for t, voulues, premiere in ((f"Nouvelles sur la carte {d['session']}", neuves - suite, True), ("Licences réorganisées", neuves & suite, False)):
                o, x = plis.get(t, ("", ""))
                dits = set(re.findall(r'href="/formation/([^"]+)"', x))
                vus += len(dits)
                if dits != voulues or (t in plis) != bool(voulues) or t in plis and bool(o) != (len(voulues) <= 12):
                    bad.append((ou, s, t, sorted(dits ^ voulues)[:4]))
                dit = plat(x)
                if voulues and (("pour la première fois" in dit) != premiere or ("pas encore publié de chiffres" in dit) != premiere or ("proposait déjà des licences dans la même discipline" in dit) == premiere):
                    bad.append((ou, s, t, "what the fold says of them"))
                if voulues and (f"Ces {len(voulues)} " in dit) != (len(voulues) > 1):
                    bad.append((ou, s, t, "the number said"))
            m = re.search(r"(\d+|Une) Licences? Portail Santé \(LPS\) (?:remplace|figure)", plat(h))
            if (0 if not m else 1 if m.group(1) == "Une" else int(m.group(1))) != lps:
                bad.append((ou, s, "the LPS", lps))
            texte = plat(re.sub(r"<li>.*?</li>|<h2>.*?</h2>", " ", h, flags=re.S)) + " " + A.title(d) + " " + A.description(d)
            for mot in INTERDITS.findall(texte.replace("ne donne aucun taux d'accès", "")):
                bad.append((ou, s, "a word that has no place here", mot))
            if re.search(r"\d\s?%|\b\d{1,2}(?:er)? (?:janvier|février|mars|avril|mai|juin|décembre)|\d{1,2}/\d{1,2}/\d{4}", plat(sans_noms(h))):
                bad.append((ou, s, "a rate or a date"))
            if f'href="{html.escape(cio["url"])}" rel="noopener">{html.escape(cio["lien"])}</a>' not in h:
                bad.append((ou, s, "the CIO link"))
    if c.real and "fr-esr-cartographie_formations_parcoursup" not in c.mod().source_url():
        bad.append(("the source", c.mod().source_url()))
    return not bad, str(bad[:4]) if bad else f"{vus} new formations"


@check("AC14 the formations the newest map no longer lists: all of them, to check with the school, never called closed nor counted above")
def ac14(c: Ctx):
    bad, vus = [], 0
    for ou, A, _, pages in c.pages():
        an, ref = (2029, {f["cod"]: (a, f["payant"]) for a, fs in ABSENTES.items() for f in fs}) if ou == "inventé" else absentes_ref(c)
        for s, d in pages.items():
            h, voulues = A.body(d), {x for x, (a, _) in ref.items() if a == d["academie"]}
            plis = PLI_ABSENT.findall(h)
            if len(plis) != bool(voulues):
                bad.append((ou, s, "folds", len(plis), len(voulues)))
                continue
            if not voulues:
                continue
            ouvert, titre, tete, x = plis[0]
            dits, dit, vus = re.findall(r'href="/formation/([^"]+)"', x), plat(x), vus + len(voulues)
            if set(dits) != voulues or len(dits) != len(voulues) or set(dits) & set(codes(d)):
                bad.append((ou, s, sorted(set(dits) ^ voulues)[:4]))
            if ouvert or titre != f"Absentes de la carte {d['session']}" or ">à vérifier</span>" not in tete or entier(plat(tete)) != len(voulues):
                bad.append((ou, s, "its head", titre, plat(tete)))
            if '<p class="warn">' not in x or f"chiffres officiels de {an}" not in dit or f"sur la carte Parcoursup {d['session'] - 1}." not in dit or f"sur celle de {d['session']}" not in dit or "vérifiez auprès" not in dit or "peut-être encore annoncée" not in dit:
                bad.append((ou, s, "what it says", dit[:200]))
            une, phrase = len(voulues) == 1, plat(re.search(r'<p class="warn">(.*?)</p>', x, re.S).group(1)) if '<p class="warn">' in x else ""
            if re.search(r"ferm(?!er\b)|supprim|n'existe", phrase) or f"{'Elle a' if une else 'Elles ont'} pu fermer, changer de nom ou être réorganisée{'' if une else 's'}." not in phrase:
                bad.append((ou, s, "called closed, or no longer the approved words", phrase))
            if not phrase.startswith("Cette formation était " if une else f"Ces {len(voulues)} formations étaient "):
                bad.append((ou, s, "the count in its sentence", phrase[:60]))
            lignes = {cod: html.unescape(v) for cod, v in re.findall(r'href="/formation/([^"]+)">[^<]*</a> <small>(.*?)</small>', x)}
            if not trie([v.rsplit(", ", 1)[-1] for v in lignes.values()]):
                bad.append((ou, s, "order", list(lignes.values())[:5]))
            if ou != "inventé":                                          # the town the map before printed; no name both new and gone on one page
                bad += [(s, cod, "town", lignes.get(cod), communes(c).get(cod)) for cod in voulues if not lignes.get(cod, "").endswith(communes(c).get(cod) or "?")][:3]
                cle = lambda f: (" ".join(norm_rt(f["etablissement"])), " ".join(norm_rt(f["formation"])), tuple(f["villes"]))  # noqa: E731
                ici = {cle(f) for t in d["types"] for g in t["groupes"] for f in g["formations"]}
                bad += [(s, f["cod"], "listed as new or open under the same name", cle(f)) for f in d["absentes"] if cle(f) in ici][:3]
    if c.real:
        noms = [(d["slug"], f["etablissement"], f["villes"], f["formation"]) for d in c.pages()[1][3].values() for f in d["absentes"]]
        if deux := [x for x in noms if noms.count(x) > 1]:
            bad.append(("lines a student cannot tell apart", len(deux), deux[:3]))
        t = next(d for d in c.pages()[1][3].values() if d["academie"] == "Toulouse")
        ici = {f["cod"]: f for f in t["absentes"]}
        for cod in ("4052", "4053"):                                   # the owner's own search: true while the newest map leaves them out
            if cod not in carte_ref.codes(c.con) and "Déodat de Séverac" not in ici.get(cod, {}).get("etablissement", ""):
                bad.append(("the owner's case", cod))
    return not bad, str(bad[:4]) if bad else f"{vus} formations"


@check("AC15 health studies: no LPS here and the PASS, L.AS gone from the map: the page says it, with their number; no other page does")
def ac15(c: Ctx):
    bad, dites = [], []
    for ou, A, _, pages in c.pages():
        if ou == "inventé":
            an, ref = 2029, {a: (sum(x.values()), " et ".join(m for f, m in (("PASS", "PASS"), ("Licence_Las", "L.AS")) if f in x)) for a, x in SANTE_PARTIE.items() if a != "Lille"}
        else:
            r = reference(c)                                                 # it finds the LPS too
            an, lps = absentes_ref(c)[0], {a for x in c.partage["lps"] if x in r for a in r[x][0]}
            ref, reste = {}, set()
            for a, p, l, sur in c.con.execute("""SELECT f.acad_mies, count(*) FILTER (WHERE f.fili = 'PASS'), count(*) FILTER (WHERE f.fili = 'Licence_Las'), count(n.cod_aff_form)
                    FROM core.formation_year f LEFT JOIN core.carto_nouvelle n USING (cod_aff_form) WHERE f.session = ? AND f.fili IN ('PASS', 'Licence_Las')
                    GROUP BY 1""", [an]).fetchall():
                reste |= {a} if sur else set()
                if a not in lps and not sur:
                    ref[a] = (p + l, " et ".join(m for k, m in ((p, "PASS"), (l, "L.AS")) if k))
            ref = {} if reste else ref                                   # one PASS still on the map: the ordinary lists
        for s, d in pages.items():
            m = re.findall(r'<section class="card dp-sante">(.*?)</section>', A.body(d), re.S)
            if len(m) != (d["academie"] in ref):
                bad.append((ou, s, len(m), ref.get(d["academie"])))
            elif m:
                n, quoi = ref[d["academie"]]
                dit, compte = plat(m[0]), f"comptait {n} formations {quoi}. Aucune n'est sur" if n > 1 else f"comptait une formation {quoi}. Elle n'est pas sur"
                dites.append(s)
                if f"En {an}, cette académie {compte} la carte Parcoursup {d['session']}, où l'académie n'a pas non plus de Licence Portail Santé (LPS)." not in dit \
                        or not dit.endswith("Demandez à votre université comment entrer dans ces études.") or not dit.startswith("Médecine, pharmacie, dentaire, sage-femme à vérifier ") or "à vérifier" not in dit or "Licence Portail Santé</h2>" in A.body(d):
                    bad.append((ou, s, dit))
        parle = [d for d in pages.values() if 'dp-sante' in A.body(d)]                      # a map that still lists a PASS somewhere: nothing is said to have left
        bad += [(ou, d["academie"], "said while a PASS is still on the map") for d in parle[:3] if "dp-sante" in A.body({**d, "sante_remplacee": False})]
    return not bad, str(bad[:4]) if bad else str(dites)


@check("AC8 a hostile name is escaped in the html, the addresses and the structured data")
def ac8(c: Ctx):
    from suptracker import seo as SEO
    A, _, inv = invente(c)
    d = next(x for s, x in inv.items() if s.startswith("hostile"))
    bad, url = [], "https://supcompass.test" + d["url"]
    h, tete = A.body(d), SEO.head_tags(A.title(d), A.description(d), url, True, A.ld(d, url, "https://supcompass.test"))
    for quoi, t in (("body", h), ("list", A.index_body(A.catalogue(None))), ("head", tete), ("a neighbour", A.body(inv["lille"]))):
        if "<img" in t:
            bad.append((quoi, t[max(0, t.index("<img") - 60):t.index("<img") + 40]))
    for x in ("Type", "Groupe", "Etab", "Ville", "Formation", "Hostile"):
        if x.lower() + "&quot;&gt;&lt;img" not in h.lower():
            bad.append(("not printed at all", x))
    if re.search(r'href="(?!/|https://|#)', h) or any(re.search(r'[<>"\s]', html.unescape(u)) for u in re.findall(r'href="([^"]*)"', h)):
        bad.append("an address")
    ld = re.findall(r'<script type="application/ld\+json">(.*?)</script>', tete, re.S)
    if len(ld) != 1 or HOSTILE not in json.loads(ld[0])["@graph"][0]["name"]:
        bad.append(("structured data", len(ld)))
    q = dict(parse_qsl(unquote(next(g["carte"] for t in d["types"] for g in t["groupes"] if len(g["formations"]) > 1).split("/recherche/")[1])))
    if q.get("m") != f"Type{HOSTILE}::Paire{HOSTILE}" or q.get("f_app") != "non":
        bad.append(("a link", q))
    return not bad, str(bad[:4])


def phrases(t):
    return [p for p in re.split(r"(?<=[.!?])\s+", t.strip()) if p]


@check("AC9 one title and one description each, sentences of 30 words at most, « vous », the right article")
def ac9(c: Ctx):
    bad = []
    for ou, A, con, pages in c.pages():
        tetes = [(A.title(d), A.description(d)) for d in pages.values()] + [(A.index_title(A.catalogue(con)), A.index_description(A.catalogue(con)))]
        for i in (0, 1):
            if len({t[i] for t in tetes}) != len(tetes):
                bad.append((ou, "twice the same", ("title", "description")[i]))
        for s, d in pages.items():
            h = A.body(d)
            lus = [plat(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", h, re.S)] + [plat(x) for x in re.findall(r"<li>(?!<a).*?</li>", h, re.S)] + [A.description(d)]
            for p in (p for t in lus for p in phrases(t)):
                if len(p.split()) > 30 or re.search(r"\b(tu|toi|ton|tes|te)\b", p, re.I):
                    bad.append((ou, s, len(p.split()), p[:90]))
            nom = html.unescape(re.search(r"<h1>(.*?)\u00a0: les formations", h).group(1))
            juste = nom == "Polynésie française" if s == POLY else (nom.startswith("Académie d'") if cles(d["academie"])[0][0] in "aeiou" else nom.startswith("Académie de "))
            if not juste or s == POLY and "académie de" in plat(re.sub(r'<details class="card dp-type dp-autres">.*', "", h, flags=re.S)).lower() + A.title(d).lower():
                bad.append((ou, s, "its name", nom))
            if f"Parcoursup {d['session']}" not in A.title(d) or "hors apprentissage" not in A.title(d) + "|" or "hors apprentissage" not in A.description(d):
                bad.append((ou, s, "the head", A.title(d)))
            if ou == "entrepôt" and len(A.description(d)) > 185:
                bad.append((s, "a description too long", len(A.description(d))))
    return not bad, str(bad[:4])


@check("AC10 (--real) the stored answers give the layer's page; light, the map read once for all of them")
def ac10(c: Ctx):
    if not c.real:
        return True, "skipped (no --real)"
    from suptracker import precomp as PC
    A, bad, lourd, lus = c.mod(), [], 0, []
    if PC.stored(c.con, "carte_couche_base") is None:
        bad.append("no stored answer in this warehouse")
    couche, A._couche = A._couche, lambda con: (lambda x: (lambda: lus.append(1) or x[0](), x[1]))(couche(con))
    A._IDX.clear()
    if not A.page(c.con, "lille") or not A.page(c.con, "reims") or len(lus) != 1:
        return False, f"the map read {len(lus)} times for two pages"
    direct = Ctx(c.db, True, **c.src).mod()
    direct.PC = types.SimpleNamespace(stored=lambda con, name: None)
    for s, d in c.pages()[1][3].items():
        h = A.body(d)
        if h != direct.body(direct.page(c.con, s)):
            bad.append((s, "not the layer's page"))
        if A.body(A.page(c.con, s)) != h:
            bad.append((s, "another page the second time"))
        lourd = max(lourd, len(h.encode()))
    A._couche = couche
    if lourd > 90_000 or len(lus) != 1:
        bad.append((f"{lourd} bytes", f"the map read {len(lus)} times"))
    return not bad, str(bad[:4]) if bad else f"{lourd / 1000:.0f} KB at most"


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const [base, liens] = process.argv.slice(1), b = await chromium.launch(), out = { pages: [], liens: [] };
  for (const [w, scheme] of [[390, 'light'], [390, 'dark'], [320, 'light']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 844 }, colorScheme: scheme, isMobile: true, hasTouch: true });
    for (const u of ['/academie/lille', '/academie/mayotte', '/academie/polynesie-francaise', '/academies', '/#/academie/lille', '/#/academies']) {
      const p = await ctx.newPage(), errs = []; p.on('pageerror', (e) => errs.push(String(e)));
      const brut = u.includes('#') ? null : /<title>([^<]*)/.exec(await (await fetch(base + u)).text())[1];
      await p.goto(base + u); await p.waitForFunction(() => document.querySelector('#view').dataset.rendered === 'academie' && document.querySelector('#view .dp-list'), null, { timeout: 60000 });
      await p.evaluate(() => document.querySelectorAll('#view details').forEach((d) => { d.open = true; }));
      const r = await p.evaluate(() => ({ titre: document.title, large: document.documentElement.scrollWidth - document.documentElement.clientWidth, h1: document.querySelectorAll('#view h1').length,
        courts: [...document.querySelectorAll('#view .dp-list li > a, #view .dp-neuves li > a, #view summary, #view .btnlink, #view a.lien-seul')].filter((e) => e.getBoundingClientRect().height < 43.5).map((e) => e.textContent).slice(0, 4) }));
      out.pages.push({ u, w, scheme, errs, brut, ...r }); await p.close();
    }
    await ctx.close();
  }
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 } });
  await ctx.route('**/tile.openstreetmap.org/**', (q) => q.abort());
  for (const [u, n] of JSON.parse(liens)) {
    const p = await ctx.newPage(); await p.goto(base + u);
    const lu = await p.waitForFunction(() => { const m = /(\d[\d\s]*)\sformations?\scorrespond/.exec(document.querySelector('#view').textContent); return m && m[1].replace(/\D/g, ''); }, null, { timeout: 60000 }).then((x) => x.jsonValue(), () => null);
    out.liens.push([u, n, Number(lu)]); await p.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("AC11 (--browser) 320 and 390 px, light and dark: no error, nothing sideways, the server's title, six links on their number")
def ac11(c: Ctx):
    if not c.browser or not c.real or not shutil.which("node"):
        return True, "skipped (no --browser, no --real or no node)"
    from redteam_diplomes import server
    pages, A = c.pages()[1][3], c.mod()
    liens = [liens_carte(A, pages[s])[i] for s, i in (("lille", 0), ("reims", 0), ("versailles", 0), ("paris", 5), ("mayotte", 1), (POLY, 0))]
    with server(Path(c.db)) as base:
        r = nodefile.run([shutil.which("node"), "-e", BROWSER, base, json.dumps(liens)], capture_output=True, text=True, timeout=170, cwd=str(ROOT))
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    o = json.loads(r.stdout.strip().splitlines()[-1])
    bad = [x for x in o["pages"] if x["errs"] or x["large"] > 0 or x["courts"] or x["h1"] != 1 or x["brut"] and html.unescape(x["brut"]) != x["titre"]]
    bad += [x for x in o["liens"] if x[1] != x[2]]
    return not bad, str(bad[:4]) if bad else f"{len(o['pages'])} views, links {[x[1:] for x in o['liens']]}"


VUE = r"""
let routeSeq = 1, attente; const NF_WHAT = { academie: "x" }, DIPLOME_SLUG = /^[a-z0-9][a-z0-9-]*$/, appels = [];
const page = (html) => ({ innerHTML: html, dataset: {}, querySelector(s) { const k = /data-seo="([^"]+)"/.exec(s)[1]; const m = new RegExp(`data-seo="${k}"(?: data-key="([^"]*)")?`).exec(this.innerHTML); return m ? { dataset: { key: m[1] } } : null; } });
let $view = page(''); const api = (u) => { appels.push(u); return new Promise((ok) => { attente = ok; }); };
__VUE__
(async () => {
  const out = {};
  $view = page('<article data-seo="academie" data-key="lille">SERVEUR</article>'); await viewAcademie('lille'); out.garde = [$view.innerHTML.includes('SERVEUR'), appels.length];
  let p = viewAcademie('reims'); attente({ html: '<article data-seo="academie" data-key="reims">REIMS</article>' }); await p; out.reims = [$view.innerHTML.includes('REIMS'), appels.pop()];
  p = viewAcademie(''); attente({ html: '<article data-seo="academies">LISTE</article>' }); await p; out.liste = [$view.innerHTML.includes('LISTE'), appels.pop()];
  p = viewAcademie('paris'); routeSeq = 2; $view.innerHTML = 'AUTRE PAGE'; attente({ html: 'PARIS' }); await p; out.tard = $view.innerHTML;
  appels.length = 0; out.faux = await viewAcademie('../x').then(() => 'ouvert', (e) => [e.status, appels.length]);
  out.routes = ['/academie/lille', '/academie/aix-marseille/', '/academies', '/academie/Lille', '/academie/a/b', '/academies/x'].map((u) => pathRoute(u, ''));
  console.log(JSON.stringify(out));
})();
"""


@check("AC12 the app's view keeps the server's html and never draws a late answer over another page")
def ac12(c: Ctx):
    if 'if (a === "academie" || a === "academies") return await viewAcademie(a === "academie" ? b || "" : "");' not in c.js:
        return False, "the route"
    if not shutil.which("node"):
        return True, "skipped: node is not installed"
    from redteam_recherche import top
    r = nodefile.run([shutil.which("node"), "-e", VUE.replace("__VUE__", top(c.js, "viewAcademie") + "\n" + top(c.js, "pathRoute"))], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    o = json.loads(r.stdout)
    want = {"garde": [True, 0], "reims": [True, "/api/academie/reims"], "liste": [True, "/api/academies"], "tard": "AUTRE PAGE", "faux": [404, 0]}
    bad = [(k, o[k]) for k in want if o[k] != want[k]]
    if o["routes"][:3] != ["/academie/lille", "/academie/aix-marseille", "/academies"] or any(str(x or "").startswith("/academie") for x in o["routes"][3:]):
        bad.append(o["routes"])
    return not bad, str(bad)


# ------------------------------------------------------------------ mutants
REELS = ("the département for the town", "a licence left out because of one already beside it", "one gone since the map before", "the PASS and L.AS among them", "a renumbered formation called absent", "the fee-charging absent ones not said")


def mutants(c: Ctx):
    def m(s, a, b):
        assert s.count(a) == 1, (s.count(a), a)
        return s.replace(a, b)
    a, seo, js = c.src["academies"], c.src["seo"], c.js
    lieux = '{x.get("academie"), *(p[4] for p in (x.get("lieux") or {}).get("points") or [])}'
    yield "AC1", "the offers of the map before counted", {"academies": m(a, 'if x.get("pas_encore") or x.get("stats")', 'if x.get("stats")')}
    yield "AC1", "the other campuses forgotten", {"academies": m(a, lieux, '{x.get("academie")}')}
    yield "AC1", "a double licence counted twice", {"academies": m(a, '"n": len({f["cod"] for g in gs for f in g["formations"]})', '"n": sum(len(g["formations"]) for g in gs)')}
    yield "AC1", "the second discipline forgotten", {"academies": m(a, 'sorted({x["groupe"], x.get("groupe2")} - {None})', '[x["groupe"]]')}
    yield "AC2", "apprenticeship offers listed", {"academies": m(a, 'f = None if not x["initiale"] else {', "f = {")}
    yield "AC3", "a page for « Étranger »", {"academies": m(a, 'SANS_PAGE = ("Etranger", ', 'SANS_PAGE = ("X", ')}
    yield "AC3", "pages without a newest map", {"academies": m(a, '    if not CS.etat(con)["actif"]:\n        return None\n', "")}
    yield "AC4", "the apprentices left in", {"academies": m(a, '("f_app", "non"), ', "")}
    yield "AC4", "the accented name in the link", {"academies": m(a, '"carte": carte_link(a, d, g)', '"carte": carte_link(a, d, c["noms"].get((d, g), g))')}
    yield "AC4", "the place written without its accents", {"academies": m(a, 'qs = [("lieu", f"Académie {_de(acad_label(a))}")', 'qs = [("lieu", acad_label(a))')}
    yield "AC5", "the diplomas by size", {"academies": m(a, 'sorted(gs, key=lambda g: (k(g["nom"]), g["nom"]))', 'sorted(gs, key=lambda g: -len(g["formations"]))')}
    yield "AC5", "the types by size", {"academies": m(a, "for d in sorted(types, key=lambda d: (k(d), d)):", "for d in sorted(types, key=lambda d: -len(types[d])):")}
    yield "AC6", "the badge lost on a line", {"academies": m(a, '{_payant() if fs[0]["payant"] else ""}</li>', "</li>")}
    yield "AC6", "the badge lost on a new formation", {"academies": m(a, '{_payant() if f["payant"] else f" ', '{"" if f["payant"] else f" ')}
    yield "AC6", "the fee-charging ones of a line not said", {"academies": m(a, 'p = sum(f["payant"] for f in fs)', "p = 0")}
    yield "AC6", "francs CFP called euros", {"academies": m(a, "if a == POLYNESIE and mot else mot", "if False else mot")}
    yield "AC7", "« ouverte en 2030 » called new", {"academies": m(a, ' and x.get("arrivee", "nouvelle") == "nouvelle"', "")}
    yield "AC7", "a licence that follows others called new", {"academies": m(a, 'if genre == "mention"} if neuves', 'if genre == "autre"} if neuves')}
    yield "AC7", "every linked formation called reorganised", {"academies": m(a, 'if genre == "mention"} if neuves', 'if genre} | {"12"} if neuves')}
    yield "AC7", "the two folds exchanged", {"academies": m(a, '(("nouvelles", False), ("renumerotees", True))', '(("nouvelles", True), ("renumerotees", False))')}
    yield "AC7", "the reorganised licences left out", {"academies": m(a, "{_nouvelles(d)}\n{_renumerotees(d)}", "{_nouvelles(d)}")}
    yield "AC7", "the LPS among the new ones", {"academies": m(a, ' and f["diplome"] != NV.LPS]', "]")}
    yield "AC7", "an académie without LPS says it has some", {"academies": m(a, "    if not n:\n        return _sante_partie(d)\n    quoi", "    quoi")}
    yield "AC15", "no alert on health studies", {"academies": m(a, ">à vérifier</span></h2>", "></span></h2>")}
    yield "AC15", "nothing said without an LPS", {"academies": m(a, "        return _sante_partie(d)\n", '        return ""\n')}
    yield "AC15", "said while the PASS are still on the map", {"academies": m(a, "if not n or not d[\"sante_remplacee\"]:", "if not n:")}
    yield "AC15", "« 1 formations »", {"academies": m(a, '"Aucune n\'est") if n > 1 else', '"Aucune n\'est") if n else')}
    yield "AC15", "PASS said where there was none", {"academies": m(a, 'if p.get(f))', 'if p)')}
    yield "AC7", "a rate beside an absent formation", {"academies": m(a, "<small>{_lieu(f)}</small>", "<small>{_lieu(f)}, 34 %</small>")}
    yield "AC14", "the block left out", {"academies": m(a, "{_lps(d)}\n{_absentes_pli(d)}", "{_lps(d)}")}
    yield "AC14", "called closed", {"academies": m(a, "Elles ont pu fermer, ", "Elles sont fermées, ")}
    yield "AC14", "said closed in other words", {"academies": m(a, "Certaines sont peut-être encore annoncées", "Elles ont fermé. Certaines sont peut-être encore annoncées")}
    yield "AC14", "said closed at the end", {"academies": m(a, " Leur page garde les chiffres", " Elles sont fermées. Leur page garde les chiffres")}
    yield "AC14", "another list's count in its sentence", {"academies": m(a, 'f"Ces {SEO.num(n)} formations étaient', 'f"Ces {len(d["types"])} formations étaient')}
    yield "AC14", "no alert", {"academies": m(a, ">à vérifier</span> \"", "></span> \"")}
    yield "AC14", "open like the new ones", {"academies": m(a, "if n <= OUVERTES and not verifier", "if n <= OUVERTES")}
    yield "AC14", "another académie's", {"academies": m(a, 'absentes["acads"].get(a, [])', '[f for x in absentes["acads"].values() for f in x]')}
    yield "AC14", "the campaign said wrong", {"academies": m(a, '"publiees": absentes["annee"]', '"publiees": c["session"]')}
    yield "AC8", "a school unescaped", {"academies": m(a, '    return SEO.esc(", ".join([f["etablissement"]', '    return str(", ".join([f["etablissement"]')}
    yield "AC8", "a diploma unescaped", {"academies": m(a, '<li><a href="{e(g["carte"])}">{e(g["nom"])}</a>', '<li><a href="{e(g["carte"])}">{g["nom"]}</a>')}
    yield "AC8", "a type unescaped", {"academies": m(a, '<summary><h2>{e(t["diplome"])}</h2>', '<summary><h2>{t["diplome"]}</h2>')}
    yield "AC8", "a neighbour unescaped", {"academies": m(a, '<li><a href="{e(x["url"])}">{e(x["nom"])}</a></li>', '<li><a href="{e(x["url"])}">{x["nom"]}</a></li>')}
    yield "AC9", "« Académie de Amiens »", {"academies": m(a, 'return f"d\'{x}" if re.match(', 'return f"de {x}" if re.match(')}
    yield "AC9", "« Académie de Polynésie »", {"academies": m(a, 'return "Polynésie française" if a == POLYNESIE else', 'return "Académie de Polynésie" if a == POLYNESIE else')}
    yield "AC9", "one title for all", {"academies": m(a, 'return f"{d[\'nom\']} : {_formations(d[\'n\'])} Parcoursup', 'return f"Les formations Parcoursup')}
    yield "AC12", "a late answer drawn over the next page", {"js": m(js, "    const p = await api(s ? `/api/academie/${s}` : \"/api/academies\");\n    if (typeof routeSeq === \"number\" && seq !== routeSeq) return;\n",
                                                                        "    const p = await api(s ? `/api/academie/${s}` : \"/api/academies\");\n")}
    yield "AC12", "the server's html thrown away", {"js": m(js, 'if (!kept || (kept.dataset.key || "") !== s) {', "if (true) {")}
    yield "AC12", "the address unknown to the app", {"js": m(js, 'if (/^\\/academies\\/?$/.test(pathname)) return "/academies";', "")}
    if not c.real:
        return
    yield "AC14", "the département for the town", {"academies": m(a, "coalesce(k.commune, f.ville_etab)", "f.dep_lib")}
    yield "AC14", "the PASS and L.AS among them", {"academies": m(a, "list(LPSP.SANTE_FILI)]", '["X"]]')}
    yield "AC14", "a licence left out because of one already beside it", {"academies": m(a, 'if genre == "mention" and n in neuves for o', 'if genre == "mention" for o')}
    yield "AC14", "a renumbered formation called absent", {"academies": m(a, "        if cod not in ailleurs:", "        if True:")}
    yield "AC14", "one gone since the map before", {"academies": m(a, "AND k.carto_session = ?", "AND k.carto_session >= ? - 5")}
    yield "AC6", "the fee-charging absent ones not said", {"academies": m(a, '"payant": CA.statut_of(contrat) == "prive"})', '"payant": False})')}
    yield "AC2", "the withdrawn formations listed", {"academies": m(a, "    return lire, st[\"etag\"]\n", "    return (lambda: (rows := lire()) + [{**rows[0], 'cod_aff_form': r, 'initiale': True} for r in CS.retirees(con)]), st[\"etag\"]\n")}
    yield "AC3", "the pages missing from the sitemap", {"seo": m(seo, " + academies.sitemap_paths(con)", "")}
    yield "AC3", "no link from the page of a formation", {"seo": m(seo, "return f'<a href=\"{esc(url)}\">{nom}</a>' if url else nom", "return nom")}
    yield "AC10", "the map read again at each page", {"academies": m(a, 'return CA.once(_IDX, (CA._fingerprint(con), etag), lambda: _build(con, lire()))', 'return _build(con, lire())')}
    yield "AC10", "a page the layer does not give", {"academies": m(a, 'return [CA.dec(r, p["kinds"], p["strings"], True) for r in p["rows"]]', 'return [CA.dec(r, p["kinds"], p["strings"], True) for r in p["rows"][:-300]]')}


@check("AC13 every seeded bug is caught by the check it targets")
def ac13(c: Ctx):
    fns, vus, rates = {n.split()[0]: f for n, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        if cible in ("AC4", "AC12") and not shutil.which("node"):
            continue
        # the invented map is enough for most of them; a bug only the warehouse shows is read there
        reel = c.real and (cible in ("AC2", "AC3", "AC10") or nom in REELS)
        try:
            ok = fns[cible](Ctx(c.db, reel, partage=c.partage if reel else None, **{**c.src, **over}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        vus += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{vus} mutants; survivors {rates}"


def run(db, real=False, browser=False, checks=None):
    c, out = Ctx(db, real, browser), []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=Path(os.environ.get("SUPTRACKER_DB") or ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser, {x for x in a.checks.split(",") if x})
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:1200])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
