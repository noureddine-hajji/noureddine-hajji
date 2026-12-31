"""Same addresses, same answers, byte for byte: the comparison harness of a change of the server's code that must change nothing.

    python scripts/comparer_api.py appels --sortie appels.json                       # the calls, drawn once from the warehouse
    python scripts/comparer_api.py capturer --racine <tree> --appels appels.json --sortie avant.sqlite
    python scripts/comparer_api.py comparer avant.sqlite apres.sqlite                 # exit code 1 on any difference

A capture imports `suptracker.api` of the tree it is given, in its own process and one process per setting (SETTINGS), and speaks ASGI
to the app directly: no HTTP client in between, so the headers are compared as sent (names, values, order, repeats) and the body as
sent (compressed when it is). After the calls it reads what they left behind: the audience counters and the messages' store.
What may differ between two runs of the SAME code is named in VOLATILE, and nowhere else; everything else must be identical.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from urllib.parse import quote, unquote, urlencode

HOST = "suptracker.example"
TOKEN = "jeton-de-comparaison-0123456789"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/142.0 Safari/537.36"
# one process per setting: the environment is read at import or at the first request
SETTINGS = {
    "normal": {},
    "sans_entrepot": {"SUPTRACKER_DB": "/nonexistent/suptracker.duckdb"},
    "sans_jeton": {"SUPTRACKER_STATS_TOKEN": ""},
    "apercu": {"VERCEL_ENV": "preview", "VERCEL_GIT_COMMIT_REF": "claude/essai", "VERCEL_GIT_COMMIT_SHA": "0123456789abcdef"},
    "occupe": {},                       # every turn of the bounded computations taken: « très demandé », 503 to try again
}
# the only differences accepted between two captures, each with its reason
VOLATILE = {
    "message-id": "the random half of a contact message's identifier (AAAAMMJJ-<12 hexadecimal digits>); the body that carries it is compared "
                  "decompressed without its compressed length, and the owner's list, sorted by it, in the order of the messages' own text",
    "hour": "the hour in the key `occ:<hour>` of the counters (refusals by hour); the DAY is compared: take both captures the same day",
    "expiry": "the expiry times (columns `exp`) of the counters' and messages' stores",
}
HEURE = re.compile(rb"occ:\d\d")
MESSAGE = re.compile(rb"(20\d{6}-)[0-9a-f]{12}")


# ------------------------------------------------------------------------------------------------------------ the calls
def _get(path, params=None, setting="normal", headers=None, method="GET", raw=None):
    q = raw if raw is not None else urlencode(params or {})
    return {"setting": setting, "method": method, "target": path + (f"?{q}" if q else ""), "headers": headers or {}, "body": None}


def _post(path, body, setting="normal", headers=None, ctype="application/json"):
    h = {**({"content-type": ctype} if ctype else {}), **(headers or {})}
    b = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
    return {"setting": setting, "method": "POST", "target": path, "headers": h, "body": b}


def _prive(path, params, **k):
    return _post(path, {"params": urlencode(params)}, **k)


def appels(db: Path) -> list[dict]:
    import duckdb
    con = duckdb.connect(str(db), read_only=True)

    def col(sql, *p):
        return [r[0] for r in con.execute(sql, list(p)).fetchall()]
    last = col("SELECT max(session) FROM core.formation_year")[0]
    # a fixed draw (the order of the codes' md5), every type of diploma seen
    fili = col("SELECT DISTINCT fili FROM core.formation_year WHERE session = ? AND fili IS NOT NULL ORDER BY 1", last)
    by = {f: col("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fili = ? ORDER BY md5(cod_aff_form) LIMIT 5", last, f) for f in fili}
    cods = [c for i in range(5) for f in fili for c in by[f][i:i + 1]]
    old = col("""SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE cod_aff_form NOT IN
                 (SELECT cod_aff_form FROM core.formation_year WHERE session = ?) ORDER BY md5(cod_aff_form) LIMIT 4""", last)
    news = col("""SELECT DISTINCT cod_aff_form FROM core.cartographie WHERE cod_aff_form NOT IN
                  (SELECT cod_aff_form FROM core.formation_year) ORDER BY md5(cod_aff_form) LIMIT 6""")
    lignees = col("SELECT DISTINCT lineage_id FROM core.lineage WHERE cod_aff_form IN (SELECT unnest(?)) ORDER BY 1 LIMIT 8", cods[:12])
    mets = col("SELECT DISTINCT met_id FROM core.onisep_metier_fiche ORDER BY md5(met_id) LIMIT 8")
    acads = col("SELECT DISTINCT acad_mies FROM core.formation_year WHERE session = ? AND acad_mies IS NOT NULL ORDER BY 1", last)
    tracks = col("SELECT fil_lib_voe_acc FROM core.formation_year WHERE session = ? GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 5", last)
    con.close()
    a: list[dict] = []
    # ---- formations
    for c in cods[:45]:
        a.append(_get(f"/api/formation/{c}"))
    for c in cods[:4]:
        a += [_get(f"/api/formation/{c}", {"session": s}) for s in (last - 1, last + 1)]
    a += [_get(f"/api/formation/{c}") for c in (*old, *news, "999999999", "abc", "0", "1' OR 1=1", "%00", "é")]
    a += [_get("/api/formation/" + cods[0], {"session": s}) for s in (1999, 2100, "x", "")]
    a += [_get(f"/api/lineage/{quote(str(x), safe='')}") for x in (*lignees, "inconnue", "x' --")]
    a += [_get("/api/compare", {"ids": ",".join(cods[i:i + n])}) for i, n in ((0, 1), (2, 2), (4, 6), (4, 6), (0, 9))]
    a += [_prive("/api/compare", {"ids": ",".join(cods[8:11])}), _prive("/api/compare", {"ids": "999999999"}), _prive("/api/compare", {"ids": ""}),
          _prive("/api/compare", {"ids": ",".join(cods[:3]), "session": last - 1}), _get("/api/compare"), _get("/api/compare", {"ids": "1" * 400})]
    a += [_get("/api/specialites"), _get("/api/specialites", {"session": last - 1}), _get("/api/specialites", {"formation_type": "inconnu"})]
    a += [_get("/api/filiere", {"fil": t}) for t in (*tracks, "Nulle part")] + [_get("/api/filiere")]
    a += [_get(p) for p in ("/api/verification", "/api/continuity", "/api/journey/persona", "/api/sources", "/api/meta", "/api/meta")]
    # ---- the map, the zones, the student's lists
    a += [_get(p) for p in ("/api/carte", "/api/carte/absentes", "/api/frais", "/api/comprendre", "/api/observatoire", "/api/journey/vocab")]
    a += [_get("/api/carte/avant", {"cod": c}) for c in (*news[:4], cods[0], "abc", "1" * 30)] + [_get("/api/carte/avant")]
    types = _facettes(db)[:9] + ["Inconnu"]
    a += [_get("/api/carte/formations", {"diplome": t}) for t in types[:6]] + [_get("/api/carte/formations", {"diplome": "Licence", "mention": "Droit"})]
    a += [_get("/api/selectivite", {"diplome": t}) for t in types]
    for enc in ("br", "gzip", "identity", "br;q=0, gzip", None):
        h = {"accept-encoding": enc} if enc is not None else {"accept-encoding": ""}
        a += [_get("/api/carte/couche", {"partie": p}, headers=h) for p in ("base", "details")]
        a += [_get(p, headers=h) for p in ("/api/communes", "/api/jpo/agenda", "/api/reconnaissance", "/static/app.js", "/static/style.css", "/")]
    a += [_get("/api/carte/couche", {"partie": "tout"}), _get("/api/carte/couche", headers={"if-none-match": '"x"'})]
    specs = _doublettes(db) + [("MATHS", "MATHS"), ("MATHS", "ZZZ"), ("", "")]
    for t in types[:5]:
        s1, s2 = specs[0]
        for lec in (None, "true", "false", "colonnes", "prete"):
            p = {"diplome": t, "mention_bac": "ab", "spe1": s1, "spe2": s2, **({"lecture": lec} if lec else {})}
            a.append(_get("/api/carte/zones", p))
    t = types[0]
    a += [_get("/api/carte/zones", {"diplome": t, "mention_bac": m, "spe1": specs[1][0], "spe2": specs[1][1], "lecture": "colonnes"})
          for m in ("sm", "rattrapage", "sansmention", "ab", "b", "tb", "tbf", "zz")]
    a += [_get("/api/carte/zones", {"diplome": t, "mention_bac": "b", "serie": s, "lecture": "colonnes"}) for s in ("bt", "bp", "xx")]
    a.append(_get("/api/carte/zones", {"diplome": "Licence", "mention": "Droit", "mention_bac": "b", "spe1": specs[1][0], "spe2": specs[1][1], "lecture": "colonnes"}))
    a += [_get("/api/carte/zones", {"diplome": t, "mention_bac": "b", "spe1": s1, "spe2": s2}) for s1, s2 in specs]
    a += [_get("/api/carte/zones", {"diplome": t, "mention_bac": "b", "spe1": specs[0][0], "spe2": specs[0][1], "moyenne": m}) for m in (14.5, 7, 21, "x")]
    a += [_get("/api/carte/zones", {"diplome": t, "mention_bac": "b", "spe1": specs[0][0], "spe2": specs[0][1], "mention": "Zzz"}),
          _get("/api/carte/zones", {"diplome": t, "mention_bac": "b", "serie": "bt", "voie": "sti2d"}), _get("/api/carte/zones"),
          _get("/api/carte/zones", {"diplome": t, "mention_bac": "b", "x": 1}), _get("/api/carte/zones", raw="diplome=a&diplome=b&mention_bac=b")]
    for n in (1, 5, 40, 41):
        a.append(_prive("/api/carte/chiffres", {"codes": ",".join(cods[:n]), "spe1": specs[0][0], "spe2": specs[0][1], "mention_bac": "ab"}))
    a += [_prive("/api/carte/chiffres", {"codes": ",".join(cods[3:9]), "serie": s}) for s in ("bt", "bp", "zz")]
    a += [_prive("/api/carte/chiffres", {"codes": c, "serie": "bt"}) for c in ("999999999", "abc", "", "1;DROP TABLE x")]
    a += [_prive("/api/carte/chiffres", {"codes": cods[0]}), _get("/api/carte/chiffres", {"codes": cods[0], "serie": "bp"})]
    a += [_get("/api/journey/stage1", {"spe1": x, "spe2": y}) for x, y in specs] + [_get("/api/journey/stage1", {"serie": s}) for s in ("bt", "bp", "bg", "q")]
    for t in _stage2_types(db):
        a += [_get("/api/journey/stage2", {"type": t, "mention": "ab", "spe1": specs[0][0], "spe2": specs[0][1]}),
              _get("/api/journey/stage2", {"type": t, "moyenne": 13.2, "spe1": specs[1][0], "spe2": specs[1][1], "academie": acads[0]}),
              _get("/api/journey/stage2", {"type": t, "mention": "b", "serie": "bt"})]
    a += [_get("/api/journey/stage2", {"type": "inconnu", "mention": "ab", "serie": "bp"}), _get("/api/journey/stage2", {"type": "inconnu"}), _get("/api/journey/stage2"),
          _get("/api/journey/stage2", {"type": "x", "serie": "bg", "mention": "ab"}), _get("/api/journey/stage2", {"type": "x", "serie": "bt", "mention": "ab", "sex": "Z"})]
    prof = {"mention": "ab", "spe1": specs[0][0], "spe2": specs[0][1], "academie": acads[1]}
    for c in cods[:14]:
        a.append(_get(f"/api/planb/{c}", prof))
    for c in cods[14:20]:
        a.append(_prive("/api/planb", {"cod": c, **prof, "pool": "true"}))
    a += [_get(f"/api/planb/{cods[0]}", {"serie": s, "moyenne": 11}) for s in ("bt", "bp")]
    a += [_get(f"/api/planb/{c}", prof) for c in ("999999999", "abc", *news[:2], *old[:1])]
    a += [_get(f"/api/planb/{cods[0]}"), _get(f"/api/planb/{cods[0]}", {"mention": "ab", "spe1": "MATHS", "spe2": "MATHS"}), _get("/api/planb"),
          _prive("/api/planb", {"cod": "abc", **prof}), _prive("/api/planb", {"cod": cods[1], **prof, "include_paid": "peut-etre"})]
    lists = [cods[:1], cods[:6], cods[6:12], [*cods[:2], *old[:1], *news[:2], "999999999"], [], ["abc"], cods[:45]]
    for ids in lists:
        i = ",".join(ids)
        a += [_prive("/api/voeux", {"ids": i, **prof}), _prive("/api/reorientation/voeux", {"ids": i}), _prive("/api/apres-juin/voeux", {"ids": i}),
              _prive("/api/liste/verifier", {"ids": i}), _prive("/api/jpo/liste", {"ids": i}), _prive("/api/jpo/liste.ics", {"ids": i}),
              _prive("/api/projet/liste", {"ids": i}), _prive("/api/voeux/completer", {"ids": i, **prof})]
    a += [_prive("/api/voeux", {"ids": ",".join(cods[:4]), "serie": s, "moyenne": m}) for s in ("bt", "bp") for m in (9, 12.3, 19)]
    a += [_prive("/api/voeux", {"ids": ",".join(cods[:4])}), _get("/api/voeux", {"ids": cods[0], "serie": "bt", "mention": "tb"}),
          _prive("/api/voeux/completer", {"ids": ",".join(cods[:3]), "serie": "bp", "mention": "b", "plus": "true", "paid": 1}),
          _prive("/api/voeux/completer", {"ids": ",".join(cods[:3]), "serie": "bt", "moyenne": 12, "pool": "true"})]
    a += [_prive("/api/apprentissage/voeux", {"ids": i}) for i in ("", ",".join(news[:4]), "abc", ",".join(map(str, range(1, 40))))]
    a += [_get(f"/api/projet/{c}") for c in (*cods[:6], *old[:1], "999999999", "abc", "٣")]
    # ---- reference answers
    a += [_get(p) for p in ("/api/lycees", "/api/calendrier", "/api/calendrier.ics", "/api/apres-juin", "/api/transports", "/api/metiers", "/api/interets",
                            "/api/metiers-apres", "/api/metiers-apres/codes", "/api/lps", "/api/diplomes", "/api/academies", "/api/academie/lille", "/api/academie/zz", "/api/sante/vitesse")]
    a += [_get(f"/api/metier/{m}") for m in (*mets, "MET.999999", "abc", "MET.1' --")]
    a += [_get("/api/reorientation", {"diplome": t}) for t in types[:4]] + [_get("/api/reorientation", {"diplome": "zz"}), _get("/api/reorientation")]
    # ---- search
    for q in ("droit lyon", "médecine", "BTS MCO ndrc", "licence économie gestion", "prépa mpsi paris", "informatique", "avocat", "infirmier toulouse avec internat",
              "maçon", "île-de-france", "kiné", "zzzzqqq", "l", " ", "%", "<script>alert(1)</script>", "' OR 1=1 --", "a" * 201, "😀", cods[0],
              f"https://dossier.parcoursup.fr/Candidat/public/fiches/afficherFicheFormation?g_ta_cod={cods[1]}", "https://example.com/", old[0], "bts apprentissage"):
        a += [_get("/api/search", {"q": q}), _prive("/api/search/codes", {"q": q, "near": acads[2]})]
    a += [_get("/api/search", {"q": "droit", **x}) for x in ({"offset": 40}, {"limit": 3, "academie": acads[0]}, {"options": "internat"}, {"options": "zz"}, {"selective": "true"},
                                                              {"fili": "BTS"}, {"near": acads[3]}, {"limit": 0}, {"limit": 201}, {"offset": -1}, {"inconnu": 1})]
    a += [_get("/api/search"), _get("/api/search/codes"), _get("/api/search/codes", {"q": "droit"}), _get("/api/search", {"q": "droit"}, method="HEAD")]
    # ---- pages of a search engine
    dip = _diplomes(db)
    for m in ("GET", "HEAD"):
        a += [_get(p, method=m) for p in ("/", "/lps", "/observatoire", "/diplomes", "/academies", "/academie/lille", "/academie/zz", "/kit", "/calendrier", "/portes-ouvertes", "/accompagner", "/premiere", "/apres-juin",
                                          "/sitemap.xml", "/robots.txt", "/google5a62cea0cce6a333.html", "/a-propos", "/contact", "/mentions-legales", "/confidentialite",
                                          "/accessibilite", "/aide", "/nos-chiffres", "/robustesse", "/robustesse-technique", "/inconnue", "/healthz", "/readyz")]
    a += [_get(f"/formation/{c}") for c in (*cods[:12], *old[:2], *news[:4], "999999999", "abc")] + [_get(f"/formation/{cods[0]}", method="HEAD")]
    a += [_get(f"/metier/{m}") for m in (*mets[:4], "MET.999999", "abc")]
    a += [_get(u) for u in dip] + [_get("/api" + u) for u in dip] + [_get("/diplome/zz/zz"), _get("/api/diplome/zz/zz"), _get("/diplome/%3Cb%3E/x")]
    a += [_get(f"/api/page/{s}") for s in ("a-propos", "contact", "mentions-legales", "confidentialite", "accessibilite", "aide", "nos-chiffres", "robustesse",
                                           "robustesse-technique", "zz", "../api")]
    a += [_get(p) for p in ("/static/stats.js", "/static/entree.js", "/static/og.png", "/static/inconnu.js", "/static/../api.py", "/static/%2e%2e/api.py", "/static/", "/static",
                            "/favicon.ico", "/docs", "/redoc", "/openapi.json", "/api/", "/api/inconnue", "//", "/formation/", "/formation/1/2")]
    a += [_get("/static/app.js", raw="v=faux"), _get("/static/app.js", headers={"range": "bytes=0-99"}), _get("/static/style.css", headers={"if-none-match": '"faux"'}),
          _get("/static/app.js", method="HEAD")]
    a += [_get("/", headers=h) for h in ({"x-forwarded-host": "supcompass.fr"}, {"x-forwarded-host": "evil.example\"><script>"}, {"x-forwarded-proto": "https"})]
    a += [_get("/robots.txt", headers={"x-forwarded-host": "supcompass.fr"}), _get("/api/version"), _get("/api/version", {"x": 1})]
    # ---- the audience
    for e in ({"t": "view", "route": "home", "device": "mobile", "first": True}, {"t": "view", "route": "fiche", "device": "mobile", "cod": cods[0]}, {"t": "view", "route": "zz"},
              {"t": "out", "cod": cods[0]}, {"t": "feedback", "page": "fiche", "vote": "up"}, {"t": "journey", "stage": "stage1"}, {"t": "action", "a": "zz"},
              {"t": "liste", "sure": True}, {"t": "liste", "sure": "oui"}, {"t": "vitesse", "page": "fiche", "device": "mobile"}, [], None, 3, {"t": 1}):
        a.append(_post("/api/e", e))
    a += [_post("/api/e", "{"), _post("/api/e", ""), _post("/api/e", "x" * 9000), _post("/api/e", {"t": "journey", "stage": "stage2"}, headers={"sec-fetch-site": "cross-site"}),
          _post("/api/e", {"t": "journey", "stage": "stage2"}, headers={"dnt": "1"}), _post("/api/e", {"t": "journey", "stage": "stage2"}, headers={"user-agent": "Googlebot"}),
          _post("/api/e", {"t": "journey", "stage": "stage2"}, headers={"origin": "https://evil.example"}), _get("/api/e")]
    own = {"authorization": f"Bearer {TOKEN}"}
    a += [_get("/api/stats", headers=own), _get("/api/stats", {"days": 7}, headers=own), _get("/api/stats", {"days": 3}, headers=own), _get("/api/stats")]
    # ---- the contact form, then the wrong tokens (the tenth closes the door: last)
    ok = {"type": "question", "message": "Bonjour, une question sur la page Mes vœux : merci d'avance.", "email": "eleve@example.org"}
    a += [_post("/api/contact", b) for b in (ok, {**ok, "email": "pas-une-adresse"}, {**ok, "type": "zz"}, {**ok, "message": ""}, {**ok, "message": "<b>x</b>" * 5}, {}, [], "{", "x" * 40000)]
    a += [_post("/api/contact", ok, ctype="text/plain"), _post("/api/contact", ok, headers={"origin": "null"}), _post("/api/contact", ok, headers={"sec-fetch-site": "cross-site"}),
          _get("/api/contact")] + [_post("/api/contact", ok) for _ in range(7)]
    a += [_get("/api/contact/messages", headers=own), _get("/api/contact/messages/zz", headers=own, method="DELETE"),
          _get("/api/contact/messages/20260101-000000000000", headers=own, method="DELETE"), _get("/api/contact/messages/zz", method="DELETE")]
    a += [_get("/api/stats", headers={"authorization": f"Bearer faux{i}"}) for i in range(11)] + [_get("/api/contact/messages", headers={"authorization": "Basic x"})]
    # ---- the private POST's own refusals, and the methods a route does not have
    v = "/api/voeux"
    a += [_post(v, b) for b in ("{", "[]", '{"params": 3}', '{"params": "' + "x" * 2100 + '"}', "x" * 3000, '{"params": "ids=é"}', "")]
    a += [_post(v, '{"params":"ids="}', ctype=None), _post(v, '{"params":"ids="}', ctype="text/plain"), _post(v, '{"params":"ids="}', headers={"content-length": "99999"}),
          _post("/api/search/codes", {"params": "q=médecine"}), _post("/api/formation/" + cods[0], {}), _post("/api/meta", {}), _post("/", {})]
    a += [_get(p, method=m) for m in ("PUT", "DELETE", "OPTIONS", "PATCH") for p in ("/api/voeux", "/", "/api/meta")]
    a += [_get("/api/meta", {"utm": "1"}), _get("/api/lycees", raw="x=1&x=2"), _get("/api/filiere", {"fil": "a" * 301}), _get("/api/carte/formations", raw="diplome=%FF%FE")]
    # ---- the other settings
    a += [_get(p, setting="sans_entrepot") for p in ("/", "/healthz", "/readyz", "/api/meta", "/api/search?q=droit", "/api/formation/1", "/formation/1", "/api/carte", "/api/carte/zones?diplome=x&mention_bac=b&serie=bt",
                                                     "/api/voeux?ids=1&serie=bt", "/api/verification", "/api/calendrier", "/api/sources", "/sitemap.xml", "/kit", "/a-propos", "/static/style.css", "/api/version", "/x")]
    a += [_get("/api/stats", setting="sans_jeton", headers=own), _get("/api/contact/messages", setting="sans_jeton", headers=own)]
    a += [_get(p, setting="apercu") for p in ("/", "/robots.txt", "/sitemap.xml", "/api/version", "/a-propos", "/formation/" + cods[0], "/kit", "/api/meta")]
    a.append(_post("/api/e", {"t": "journey", "stage": "stage1"}, setting="apercu"))
    # the site full: the first calls of each route that waits for a turn, every turn already taken
    for p in ("/api/journey/stage2", "/api/compare", "/api/carte/zones", "/api/carte/chiffres", "/api/voeux", "/api/voeux/completer", "/api/planb/", "/api/formation/"):
        a += [{**c, "setting": "occupe"} for c in a if c["setting"] == "normal" and (c["target"].startswith(p) if p.endswith("/") else c["target"].partition("?")[0] == p)][:4]
    a.append(_get("/healthz", setting="occupe"))
    return a


def _ici(db: Path):
    os.environ["SUPTRACKER_DB"] = str(db)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _facettes(db):
    _ici(db)
    import duckdb
    from suptracker import carte as CA
    f = CA.facets(duckdb.connect(str(db), read_only=True).cursor())
    return [x["label"] for x in sorted(f["diplomes"], key=lambda x: (-x["n"], x["label"]))]


def _doublettes(db):
    from suptracker import journey as J
    k = list(J.SPECIALTIES)
    return [(k[0], k[1]), (k[2], k[3]), (k[1].lower(), k[4].lower())]


def _stage2_types(db):
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    from suptracker import journey as J
    r = J.stage1_series(con.cursor(), "bt")
    return [x["type_key"] for x in r["filieres"]][:4]


def _diplomes(db):
    import duckdb
    from suptracker import diplomes as DIP
    con = duckdb.connect(str(db), read_only=True).cursor()
    return [u for u in re.findall(r'href="(/diplome/[^"]+)"', DIP.index_body(DIP.catalogue(con)))][::60][:8]


# ------------------------------------------------------------------------------------------------------------ the order of the routes
def recouvrements(routes) -> list[list]:
    """[path of the route that answers, path of the one that would have, the address, the methods] for every address two routes answer."""
    def essais(r, o):
        """The route's own path, its parameters filled in: with anything, then with the words the other one writes there."""
        a, b = r.path.strip("/").split("/"), o.path.strip("/").split("/")
        return {"/" + "/".join("zz1" if x.startswith("{") else x for x in a),
                "/" + "/".join((b[i] if i < len(b) and not b[i].startswith("{") else "zz1") if x.startswith("{") else x for i, x in enumerate(a))}

    def meth(r):
        return set(getattr(r, "methods", None) or ("GET", "HEAD"))
    rs, out = list(routes), []
    for i, a in enumerate(rs):
        for b in rs[i + 1:]:
            for u in sorted(essais(a, b) | essais(b, a)):
                if meth(a) & meth(b) and a.path_regex.match(u) and b.path_regex.match(u):
                    out.append([a.path, b.path, u, sorted(meth(a) & meth(b))])
    return out


# ------------------------------------------------------------------------------------------------------------ a capture
async def _demander(app, call: dict, n: int) -> tuple[int, list, bytes]:
    path, _, query = call["target"].partition("?")
    raw = quote(path, safe="/%:@!$&'()*+,;=~-._").encode("ascii")
    body = (call["body"] or "").encode("utf-8")
    h = {"host": HOST, "user-agent": UA, "accept-encoding": "gzip", "accept": "*/*"}
    if call["body"] is not None:
        h["content-length"] = str(len(body))
    h.update({k.lower(): v for k, v in call["headers"].items()})
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1", "method": call["method"], "scheme": "http",
             "path": unquote(raw.decode("ascii")), "raw_path": raw, "root_path": "", "query_string": query.encode("utf-8"),
             "headers": [(k.encode(), v.encode("utf-8")) for k, v in h.items()], "client": (f"192.0.2.{n % 200 + 1}", 50000), "server": (HOST, 80), "state": {}}
    sent, out = [False], {"status": 0, "headers": [], "body": b"", "n": 0}

    async def receive():
        if not sent[0]:
            sent[0] = True
            return {"type": "http.request", "body": body, "more_body": False}
        await asyncio.sleep(3600)

    async def send(m):
        if m["type"] == "http.response.start":
            out["status"], out["headers"] = m["status"], list(m["headers"])
            out["n"] += 1
        elif m["type"] == "http.response.body":
            out["body"] += m.get("body", b"")
    try:
        await app(scope, receive, send)
    except Exception as e:  # noqa: BLE001 - what escapes the app is part of the answer
        out["body"] += f"\n!! {type(e).__name__}: {e}".encode()
    if out["n"] != 1:
        out["body"] += f"\n!! {out['n']} response.start".encode()
    return out["status"], [(k.decode("latin-1"), v.decode("latin-1")) for k, v in out["headers"]], out["body"]


def _fils(args) -> None:
    """One setting, in its own process: `suptracker` is the given tree's, never this file's."""
    calls = [(i, c) for i, c in enumerate(json.loads(Path(args.appels).read_text())) if c["setting"] == args.fils]
    sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
    sys.path.insert(0, args.racine)
    import logging
    logging.disable(logging.CRITICAL)
    from suptracker import api
    assert Path(api.__file__).resolve().is_relative_to(Path(args.racine).resolve()), api.__file__
    if args.fils != "sans_entrepot":
        # one thread for DuckDB, on both sides: with several, rows an ORDER BY leaves equal come in another order from one run to the next
        # on the SAME code (found on /api/carte, /api/journey/stage1 and /api/search?q=<an old code>)
        api._con().execute("SET threads = 1")
    if args.fils == "occupe":
        gardes = {id(v): v for v in vars(api).values() if type(v).__name__ == "Memo"}.values()
        for g in gardes:
            g.wait = 0.05
            for _ in range(g.parallel):
                g._turn.acquire()
        print(f"{len(gardes)} bounds held", flush=True)
    out = sqlite3.connect(args.sortie, isolation_level=None)
    out.execute("BEGIN")

    async def tout():
        # the first wrong tokens come from one address, as an attacker's would: the counter of tries is part of what is compared
        for i, c in calls:
            n = 7 if "/api/stats" in c["target"] or "/api/contact" in c["target"] else i
            t = time.perf_counter()
            s, h, b = await _demander(api.app, c, n)
            out.execute("INSERT INTO reponses VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (i, args.fils, f"{c['method']} {c['target'][:300]}" + (f" {c['body'][:200]}" if c["body"] else ""), s, json.dumps(h), b, time.perf_counter() - t))
    asyncio.run(tout())
    d = Path(os.environ["SUPTRACKER_ANALYTICS_DIR"])
    for f in sorted(d.glob("*.sqlite")):
        db = sqlite3.connect(f)
        for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY 1").fetchall():
            cols = [c[1] for c in db.execute(f"PRAGMA table_info({t})") if c[1] != "exp"]
            rows = sorted(db.execute(f"SELECT {', '.join(cols)} FROM {t}").fetchall(), key=repr)
            out.execute("INSERT INTO traces VALUES (?, ?, ?)", (args.fils, f"{f.stem}.{t}", json.dumps(rows, ensure_ascii=False)))
    # the table of the routes, whatever the order they are declared in, then the only place where that order counts: an address two routes answer
    table = sorted([getattr(r, "path", ""), sorted(getattr(r, "methods", None) or []), type(r).__name__, getattr(r, "name", ""),
                    [[p.alias, str(p.field_info)] for p in getattr(getattr(r, "dependant", None), "query_params", [])]] for r in api.app.router.routes)
    out.execute("INSERT INTO traces VALUES (?, ?, ?)", (args.fils, "routes", json.dumps(table, ensure_ascii=False)))
    out.execute("INSERT INTO traces VALUES (?, ?, ?)", (args.fils, "which route wins", json.dumps(sorted(recouvrements(api.app.router.routes)), ensure_ascii=False)))
    out.execute("COMMIT")


def capturer(args) -> None:
    sortie = Path(args.sortie).resolve()
    sortie.unlink(missing_ok=True)
    c = sqlite3.connect(sortie)
    c.executescript("CREATE TABLE reponses (n INTEGER, reglage TEXT, appel TEXT, statut INTEGER, entetes TEXT, corps BLOB, s REAL, PRIMARY KEY (n));"
                    "CREATE TABLE traces (reglage TEXT, quoi TEXT, contenu TEXT);")
    c.close()
    racine = Path(args.racine).resolve()
    db = Path(args.entrepot).resolve() if args.entrepot else racine / "data" / "suptracker.duckdb"
    for f in (racine / "suptracker" / "static").iterdir():        # one date for both trees: a file's ETag and Last-Modified hold the hour of its checkout
        os.utime(f, (1_767_225_600, 1_767_225_600))
    for nom, extra in SETTINGS.items():
        with tempfile.TemporaryDirectory(prefix="comparer-api-") as tmp:
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SUPTRACKER_", "VERCEL", "UPSTASH", "KV_", "PYTHON"))}
            # the hash seed is fixed on both sides: `variantes` of /api/carte come out of a Python set, in another order at each start
            env.update({"SUPTRACKER_DB": str(db), "SUPTRACKER_ANALYTICS_DIR": tmp, "SUPTRACKER_ANALYTICS_SALT": "sel-de-comparaison", "PYTHONDONTWRITEBYTECODE": "1",
                        "SUPTRACKER_STATS_TOKEN": TOKEN, "PYTHONHASHSEED": str(args.hasard), **extra})
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "fils", "--fils", nom, "--racine", str(racine), "--appels", str(Path(args.appels).resolve()), "--sortie", str(sortie)],
                           env=env, cwd=racine, check=True)
    c = sqlite3.connect(sortie)
    n, s = c.execute("SELECT count(*), sum(s) FROM reponses").fetchone()
    print(f"{n} answers in {s:.0f} s; by status:", dict(c.execute("SELECT statut, count(*) FROM reponses GROUP BY 1 ORDER BY 1").fetchall()))


# ------------------------------------------------------------------------------------------------------------ the comparison
def normalise(headers: list, body: bytes) -> tuple[list, bytes, set]:
    """The answer without what VOLATILE names, and which of its entries served."""
    clair = _clair(headers, body)
    if not MESSAGE.search(clair):
        return headers, body, set()
    if clair is not body:
        headers = [[k, v] if k.lower() != "content-length" else [k, "*"] for k, v in headers]
    return headers, _messages(MESSAGE.sub(rb"\1************", clair)), {"message-id"}


def _messages(body: bytes) -> bytes:
    if not body.startswith(b'{"messages":['):
        return body
    d = json.loads(body)
    same = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode() == body         # the rewriting itself hides nothing
    d["messages"].sort(key=lambda m: json.dumps(m, sort_keys=True))
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode() + (b"" if same else b" (not the site's own JSON)")


def _clair(headers, body):
    if any(k.lower() == "content-encoding" and v == "gzip" for k, v in headers):
        try:
            return zlib.decompress(body, 31)
        except zlib.error:
            return body
    return body


def comparer(avant: str, apres: str, montrer: int = 20) -> list[str]:
    a, b = sqlite3.connect(avant), sqlite3.connect(apres)
    q = "SELECT n, reglage, appel, statut, entetes, corps FROM reponses ORDER BY n"
    ra, rb = {r[0]: r[1:] for r in a.execute(q)}, {r[0]: r[1:] for r in b.execute(q)}
    bad = [f"call {n} only on one side" for n in sorted(ra.keys() ^ rb.keys())]
    vus: dict[str, int] = {}
    for n in sorted(ra.keys() & rb.keys()):
        (reg, app, s1, h1, b1), (_, app2, s2, h2, b2) = ra[n], rb[n]
        if app != app2:
            bad.append(f"call {n}: not the same call")
            continue
        h1, b1, v1 = normalise(json.loads(h1), b1)
        h2, b2, v2 = normalise(json.loads(h2), b2)
        for v in v1 | v2:
            vus[v] = vus.get(v, 0) + 1
        why = []
        if s1 != s2:
            why.append(f"status {s1} -> {s2}")
        if h1 != h2:
            why.append(f"headers {[x for x in h1 if x not in h2]} -> {[x for x in h2 if x not in h1]}" if sorted(h1) != sorted(h2) else "headers in another order")
        if b1 != b2:
            c1, c2 = _clair(h1, b1), _clair(h2, b2)              # what was sent differs; shown decompressed
            i = next((i for i, (x, y) in enumerate(zip(c1, c2)) if x != y), min(len(c1), len(c2)))
            why.append(f"body {len(b1)} -> {len(b2)} bytes, first difference at {i}: {c1[max(0, i - 30):i + 50]!r} -> {c2[max(0, i - 30):i + 50]!r}")
        if why:
            bad.append(f"[{reg}] {app[:160]}: " + "; ".join(why))
    tr = "SELECT reglage, quoi, contenu FROM traces ORDER BY 1, 2"
    ta, tb = ({(r[0], r[1]): HEURE.sub(b"occ:**", MESSAGE.sub(rb"\1************", r[2].encode())) for r in x.execute(tr)} for x in (a, b))
    for k in sorted(ta.keys() | tb.keys()):
        if ta.get(k) != tb.get(k):
            x, y = json.loads(ta.get(k, b"[]")), json.loads(tb.get(k, b"[]"))
            if k in ta and k in tb and sorted(x, key=repr) == sorted(y, key=repr):         # sorted by the random half
                continue
            bad.append(f"trace {k[0]}/{k[1]}: only before {[r for r in x if r not in y][:4]}, only after {[r for r in y if r not in x][:4]}")
    print(f"{len(ra)} answers compared (status, headers in order, body as sent) and {len(ta)} traces; accepted: "
          + (", ".join(f"{k} ({n})" for k, n in sorted(vus.items())) or "nothing") + f"; different: {len(bad)}")
    for x in bad[:montrer]:
        print(" -", x[:700])
    return bad


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    s = p.add_subparsers(dest="quoi", required=True)
    x = s.add_parser("appels"); x.add_argument("--entrepot"); x.add_argument("--sortie", required=True)
    for nom in ("capturer", "fils"):
        x = s.add_parser(nom); x.add_argument("--racine", required=True); x.add_argument("--appels", required=True); x.add_argument("--sortie", required=True)
        x.add_argument("--entrepot"); x.add_argument("--hasard", type=int, default=0); x.add_argument("--fils")
    x = s.add_parser("comparer"); x.add_argument("avant"); x.add_argument("apres"); x.add_argument("--montrer", type=int, default=20)
    a = p.parse_args()
    if a.quoi == "appels":
        db = Path(a.entrepot) if a.entrepot else Path(__file__).resolve().parents[1] / "data" / "suptracker.duckdb"
        r = appels(db)
        Path(a.sortie).write_text(json.dumps(r, ensure_ascii=False, indent=0))
        print(len(r), "calls;", len({c["target"].split("?")[0] for c in r}), "addresses; sha256", hashlib.sha256(Path(a.sortie).read_bytes()).hexdigest()[:12])
    elif a.quoi == "capturer":
        capturer(a)
    elif a.quoi == "fils":
        _fils(a)
    else:
        return 1 if comparer(a.avant, a.apres, a.montrer) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
