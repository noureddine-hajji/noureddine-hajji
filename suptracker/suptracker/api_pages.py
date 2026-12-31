"""The pages a search engine reads, the shell of the app and its files."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import carte_suivie as CSV
from . import nouvelle as NV
from . import lps as LPSP
from . import academies as ACA
from . import config
from . import cache as CACHE
from . import precomp as PC
from . import metiers as MT
from . import kit as KIT
from . import seo as SEO
from . import vie as VIE
from . import rapports as RP
from . import observatoire as OBS
from . import sources as SRC
from . import diplomes as DIP
from . import legal as LG
from .api_socle import app, _base, _con, STATIC
from .api_reperes import _recente


@app.get("/api/page/{slug}")
def legal_page(slug: str):
    p = LG.page(slug)
    if p is None:
        raise HTTPException(404, "page inconnue")
    return p


# audit 8 ninth pass (lot W, speed): the front-end files in brotli when the deploy wrote a copy (scripts/assets_br.py) AND
# its digest still names the file (a stale copy is never sent); else the file itself (gzip by the middleware). Declared
# before the mount, so these three paths answer here; every other static path stays with StaticFiles.
_ASSET_TYPES = {"app.js": "text/javascript; charset=utf-8", "stats.js": "text/javascript; charset=utf-8",
                "style.css": "text/css; charset=utf-8"}


@lru_cache(maxsize=8)
def _asset_br(name: str):
    import hashlib
    try:
        raw = (STATIC / name).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if (STATIC / f"{name}.br.sha256").read_text().strip() != sha:
            return None
        return (STATIC / f"{name}.br").read_bytes(), sha
    except OSError:
        return None


def static_asset(name: str, request: Request):
    hit = _asset_br(name) if PC.accepts_br(request) else None
    if hit is not None:
        body, sha = hit
        return Response(body, media_type=_ASSET_TYPES[name],
                        headers={"Content-Encoding": "br", "Vary": "Accept-Encoding", "ETag": f'"{sha[:20]}-br"'})
    return FileResponse(STATIC / name, media_type=_ASSET_TYPES[name])


def _asset_route(name: str):
    def serve(request: Request):
        return static_asset(name, request)
    return serve


for _name in _ASSET_TYPES:
    app.add_api_route(f"/static/{_name}", _asset_route(_name), methods=["GET"], include_in_schema=False)

app.mount("/static", StaticFiles(directory=STATIC), name="static")


FEATURES = ["search", "analytics", "offer_timing", "offer_options", "bg_mention_bounds", "series_journey", "plan_b", "plan_b_parcours", "licence_success", "glossary", "reliability", "lycee_profile", "repere", "but_success", "master_success", "passerelles", "insertion", "prevision", "cereq", "metiers", "voeux", "metier_formations", "referentiel_metiers", "emploi_2030", "bmo_2026", "ia_exposition", "licence_master", "seo_pages", "doublettes", "rapports_publics", "carte", "comprendre_appel", "selectivite", "profil_visible", "formations_semblables", "voeux_completer", "admis_neobac", "voie_rapport", "reorientation", "calendrier", "accompagner", "premiere", "liste_partagee", "mon_profil", "navigation_parcours", "taux_profil", "filtres_avances", "cartes_resultats", "moyenne_continue", "moyenne_locale", "construire_ma_liste", "accessibilite", "carte_recherche", "conformite", "parcours_metier", "reconnaissance_vie", "voie_pro_apprentissage", "financer_etudes", "recherche_unique", "observatoire", "verifier_liste"]


@lru_cache(maxsize=1)
def _asset_version() -> str:
    """Fingerprint of the front-end files: it changes with every release, so a browser never keeps
    an old app.js after a deployment (the cause of 'features disappeared' after an update)."""
    import hashlib
    h = hashlib.sha256()
    for name in ("app.js", "stats.js", "entree.js", "style.css", "index.html"):
        h.update((STATIC / name).read_bytes())
    return h.hexdigest()[:12]


def _commit() -> str | None:
    """The deployed commit (Vercel sets VERCEL_GIT_COMMIT_SHA; Docker can pass SUPTRACKER_COMMIT)."""
    sha = os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("SUPTRACKER_COMMIT")
    return sha[:7] if sha else None


@app.get("/api/version")
def version():
    """What is live: commit, branch, front-end fingerprint and features. Never cached."""
    return JSONResponse({"commit": _commit(), "branch": os.environ.get("VERCEL_GIT_COMMIT_REF"),
                         "environment": os.environ.get("VERCEL_ENV"), "assets": _asset_version(),
                         "features": FEATURES}, headers={"Cache-Control": "no-store"})


@lru_cache(maxsize=4)
def _shell_cached(static_dir: str, v: str, commit: str | None, footer: str) -> str:
    html = (Path(static_dir) / "index.html").read_text()
    for name in ("app.js", "stats.js", "entree.js", "style.css"):
        html = html.replace(f'"/static/{name}"', f'"/static/{name}?v={v}"')
    label = commit or v
    html = html.replace("<!--legal-->", footer)
    return html.replace("<!--version-->", f'<span class="muted">version {label}</span>')


def _shell() -> str:
    return _shell_cached(str(STATIC), _asset_version(), _commit(), LG.footer())


@app.get("/")
def index(request: Request):
    base, lu = _base(request), _recente(illisible=0)
    recente = lu or None
    html = SEO.page(_shell(), SEO.home_head(base + "/", recente), SEO.home_body(recente))
    # it points to the current asset fingerprint: browsers revalidate it each time, the CDN keeps it for the deployment (sprint 4, as
    # /formation/...: the January peak opens it most); never the home written without its warehouse (a sentence is missing)
    return Response(html, media_type="text/html", headers={"Cache-Control": "no-cache" if lu == 0 else CACHE.PAGE})


# ---- Sprint 17: one indexable page per formation and per job, a sitemap and robots.txt (see seo.py) ----
def _html_404(request: Request, what: str) -> Response:
    head = SEO.head_tags(f"Page introuvable | {SEO.SITE}", what, _base(request) + "/", False, None)
    return Response(SEO.page(_shell(), head, SEO.not_found_body(what)), status_code=404, media_type="text/html")


@app.get("/formation/{cod}", include_in_schema=False)          # HEAD: the security middleware (sprint Q2)
def formation_page(cod: str, request: Request):
    if (main := CSV.principal(_con().cursor(), cod)) != cod:      # owner, 2026-12-25: two numbers, one formation, one address
        return Response(status_code=301, headers={"Location": f"/formation/{main}"})
    r = SEO.formation(_con().cursor(), cod)
    if r is None and (n := NV.vue(_con().cursor(), cod)):       # audit 10, PR 2: named, with its official fiche; audit 11, PR 8: indexed
        head = SEO.head_tags(SEO.nouvelle_title(n, SEO.nouvelle_niveau(_con().cursor(), cod)), SEO.nouvelle_text(n), f"{_base(request)}/formation/{cod}", True, None)
        voisines, est_lps = NV.voisines(_con().cursor(), cod)
        n = {**n, "taux_suivant": RP.taux_suivants(_con().cursor(), [cod]).get(cod),      # the page's own rate, few candidates included
             "academie_url": ACA.url_de(_con().cursor(), n["academie"])}
        return Response(SEO.page(_shell(), head, SEO.nouvelle_body(n, voisines, est_lps, VIE.frais_de(_con().cursor(), cod))), media_type="text/html")
    if r is None:
        return _html_404(request, f"Cette formation n'existe pas dans les données Parcoursup {config.years_span()}.")
    url = f"{_base(request)}/formation/{r['cod_aff_form']}"
    head = SEO.head_tags(SEO.formation_title(r), SEO.formation_description(r), url, r["indexable"], SEO.formation_ld(r, url))
    return Response(SEO.page(_shell(), head, SEO.formation_body(r)), media_type="text/html")


@app.api_route("/metier/{met_id}", methods=["GET", "HEAD"], include_in_schema=False)
def metier_page(met_id: str, request: Request):
    d = MT.detail(_con().cursor(), met_id) if MT.MET_ID.match(met_id or "") else None
    if d is None:
        return _html_404(request, "Ce métier n'existe pas dans les fiches Onisep.")
    url = f"{_base(request)}/metier/{d['id']}"
    head = SEO.head_tags(SEO.metier_title(d), SEO.metier_description(d), url, True, SEO.metier_ld(d, url))
    return Response(SEO.page(_shell(), head, SEO.metier_body(d)), media_type="text/html")


@app.api_route("/lps", methods=["GET", "HEAD"], include_in_schema=False)
def lps_page(request: Request):
    """Audit 11, PR 8: the Licences Portail Santé of the newest map, by académie, with Parcoursup's own rules (lps.py)."""
    ls = LPSP.lignes(_con().cursor())
    if not ls:
        return _html_404(request, "La carte Parcoursup lue par ce site ne contient pas de Licence Portail Santé.")
    base = _base(request)
    head = SEO.head_tags(LPSP.title(ls), LPSP.description(ls), base + "/lps", True, LPSP.ld(ls, base + "/lps", base))
    return Response(SEO.page(_shell(), head, LPSP.body(ls)), media_type="text/html")


@app.get("/api/lps")
def lps_api():
    """The app's #/lps view: the same html as the indexable page."""
    ls = LPSP.lignes(_con().cursor())
    if not ls:
        raise HTTPException(404, "La carte Parcoursup lue par ce site ne contient pas de Licence Portail Santé.")
    return {"html": LPSP.body(ls)}


@app.api_route("/academie/{slug}", methods=["GET", "HEAD"], include_in_schema=False)
def academie_page(slug: str, request: Request):
    """Sprint 10: every formation of the newest map in one académie, by type of diploma (academies.py); no rate."""
    d = ACA.page(_con().cursor(), slug)
    if d is None:
        return _html_404(request, ACADEMIE_404)
    base = _base(request)
    head = SEO.head_tags(ACA.title(d), ACA.description(d), base + d["url"], True, ACA.ld(d, base + d["url"], base))
    return Response(SEO.page(_shell(), head, ACA.body(d)), media_type="text/html")


@app.api_route("/academies", methods=["GET", "HEAD"], include_in_schema=False)
def academies_page(request: Request):
    c = ACA.catalogue(_con().cursor())
    if c is None:
        return _html_404(request, ACADEMIE_404)
    head = SEO.head_tags(ACA.index_title(c), ACA.index_description(c), _base(request) + "/academies", True, None)
    return Response(SEO.page(_shell(), head, ACA.index_body(c)), media_type="text/html")


ACADEMIE_404 = "Cette académie n'a pas de page sur SupCompass."


@app.get("/api/academie/{slug}")
def academie_api(slug: str):
    """The app's #/academie/… view: the SAME html as the indexable page (academies.body)."""
    d = ACA.page(_con().cursor(), slug)
    if d is None:
        raise HTTPException(404, ACADEMIE_404)
    return {"titre": d["nom"], "html": ACA.body(d)}


@app.get("/api/academies")
def academies_api():
    c = ACA.catalogue(_con().cursor())
    if c is None:
        raise HTTPException(404, ACADEMIE_404)
    return {"titre": "Les formations Parcoursup par académie", "html": ACA.index_body(c)}


def _legal_route(slug: str):
    def view(request: Request):
        p = LG.page(slug)
        url = f"{_base(request)}/{slug}"
        head = SEO.head_tags(f"{p['title']} | {SEO.SITE}", p["description"], url, not SEO.is_preview(), None)
        return Response(SEO.page(_shell(), head, LG.body(slug)), media_type="text/html")
    view.__name__ = f"legal_{slug.replace('-', '_')}"
    return view


for _slug in LG.SLUGS:
    app.api_route(f"/{_slug}", methods=["GET", "HEAD"], include_in_schema=False)(_legal_route(_slug))


@app.api_route("/observatoire", methods=["GET", "HEAD"], include_in_schema=False)
def observatoire_page(request: Request):
    """Owner, 2026-11-20: the Observatoire readable by a search engine (the same figures as /api/observatoire)."""
    d = OBS.build(_con().cursor())
    url = f"{_base(request)}/observatoire"
    src = next(x["url"] for x in SRC.SOURCES if x["key"] == "parcoursup")
    head = SEO.head_tags(SEO.observatoire_title(d), SEO.observatoire_description(d), url, True, SEO.observatoire_ld(d, url, src))
    return Response(SEO.page(_shell(), head, SEO.observatoire_body(d)), media_type="text/html")


@app.api_route("/diplome/{t}/{g}", methods=["GET", "HEAD"], include_in_schema=False)
def diplome_page(t: str, g: str, request: Request):
    """Owner, 2026-12-05: one indexable page per diploma (type + mention group), every formation with its published figures."""
    d = DIP.page(_con().cursor(), t, g)
    if d is None:
        return _html_404(request, "Ce diplôme n'existe pas dans la dernière campagne Parcoursup publiée.")
    base = _base(request)
    head = SEO.head_tags(DIP.title(d), DIP.description(d), base + d["url"], d["indexable"], DIP.ld(d, base + d["url"], base))
    return Response(SEO.page(_shell(), head, DIP.body(d)), media_type="text/html")


@app.api_route("/diplomes", methods=["GET", "HEAD"], include_in_schema=False)
def diplomes_page(request: Request):
    c = DIP.catalogue(_con().cursor())
    head = SEO.head_tags(DIP.index_title(c), DIP.index_description(c), _base(request) + "/diplomes", True, None)
    return Response(SEO.page(_shell(), head, DIP.index_body(c)), media_type="text/html")


@app.get("/api/diplome/{t}/{g}")
def diplome_api(t: str, g: str):
    """The app's #/diplome/… view: the SAME html as the indexable page (rendered once, diplomes.body)."""
    d = DIP.page(_con().cursor(), t, g)
    if d is None:
        raise HTTPException(404, "diplôme inconnu")
    return {"titre": DIP.name(d), "html": DIP.body(d)}


@app.get("/api/diplomes")
def diplomes_api():
    con = _con().cursor()
    return {"html": DIP.index_body(DIP.catalogue(con)), "pages": DIP.pages_api(con)}


@app.api_route("/kit", methods=["GET", "HEAD"], include_in_schema=False)
def kit_page(request: Request):
    """PR T9 (owner, 2026-12-03): the teachers' kit readable without the script and in the sitemap (kit.py, one source: app.js)."""
    url = f"{_base(request)}/kit"
    head = SEO.head_tags(f"{KIT.TITLE} : préparer ses vœux Parcoursup | {SEO.SITE}", KIT.description(), url, True, KIT.ld(url))
    return Response(SEO.page(_shell(), head, KIT.body()), media_type="text/html")


for _seasonal_slug in SEO.SEASONAL_PAGES:
    def _make_seasonal(_slug=_seasonal_slug):
        def _seasonal_view(request: Request):
            url = f"{_base(request)}/{_slug}"
            head, body = SEO.seasonal_page(_slug, url)
            return Response(SEO.page(_shell(), head, body), media_type="text/html")
        _seasonal_view.__name__ = f"seasonal_{_slug.replace('-', '_')}_page"
        return _seasonal_view
    app.add_api_route(f"/{_seasonal_slug}", _make_seasonal(), methods=["GET", "HEAD"], include_in_schema=False)


@app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
def sitemap_xml(request: Request):
    paths = [] if SEO.is_preview() else SEO.sitemap_entries(_con().cursor())
    return Response(SEO.sitemap(_base(request), paths), media_type="application/xml")


@app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
def robots_txt(request: Request):
    return Response(SEO.robots(_base(request)), media_type="text/plain")


# the owner's proof for Google Search Console (their file, 26 December 2026): public by nature, served as Google gave it, for as long
# as the site stays declared there. Removing it ends the declaration
GOOGLE_PREUVE = "google5a62cea0cce6a333.html"


@app.api_route("/" + GOOGLE_PREUVE, methods=["GET", "HEAD"], include_in_schema=False)
def google_preuve():
    return Response("google-site-verification: " + GOOGLE_PREUVE, media_type="text/html")
