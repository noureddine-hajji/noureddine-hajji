"""One page per académie (sprint 10): every formation of the newest Parcoursup map there, by type of diploma, then by diploma.

The pages of `diplomes.py` answer « where is this diploma? »; these answer « what is there near me? ». They hold names, places, statuses and
counts of formations, never a rate, a median, a number of vœux or an order by size. Apprenticeship is counted apart: the app opened by a
page's links keeps the box « Hors apprentissage » and shows the very number printed here (red team AC4).

Read from the answers the data build stores (the map's layer, the diplomas' names), so a server just started does not rebuild the layer.
Rendered ONCE, here, for the indexable page (/academie/<slug>, /academies) and the app (#/academie/…, through /api/academie/…).
Red team scripts/redteam_academies.py."""
from __future__ import annotations

import gzip
import json
import re

from . import aide as AIDE
from . import avant as AV
from . import carte as CA
from . import carte_suivie as CS
from . import lps as LPSP
from . import nouvelle as NV
from . import precomp as PC
from . import seo as SEO
from . import sources as SRC
from . import vie as VIE
from .diplomes import PAID_TXT, acad_label
from .diplomes_liens import SLUG, SLUG_MAX, _by_cod, slug

SANS_PAGE = ("Etranger", "Nouvelle-Calédonie")          # not an académie; one formation
# a vice-rectorat: never called « académie » on its page. Its fiches print their fees in francs CFP, which the site's badge reads as euros
POLYNESIE = "Polynésie Française"
OUVERTES = 12                                           # the new formations' fold is open up to this many (as on the diploma pages)
# how the description names what an académie has, in this order (the words of the search page's own types)
FAMILLES = (("licences", ("Licence",)), ("BUT", ("BUT",)), ("BTS", ("BTS - BTSA - BTSM",)),
            ("classes prépas", ("CPGE scientifique", "CPGE ECG", "CPGE ECT", "CPGE économique (ENS)", "CPGE littéraire")),
            ("écoles", ("Écoles d'ingénieurs", "Écoles de commerce et de management")))
_IDX: dict = {}
_ABS: dict = {}


# ------------------------------------------------------------------------- data
def _couche(con):
    """(the layer's formations, the key they are kept under): the build's stored answer, else the layer itself."""
    st = PC.stored(con, "carte_couche_base")
    if st is None:
        return lambda: [{**x, "diplome": d} for d, rows in CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0].items() for x in rows], None

    def lire():
        p = json.loads(gzip.decompress(st["gzip"]))
        return [CA.dec(r, p["kinds"], p["strings"], True) for r in p["rows"]]
    return lire, st["etag"]


def _build(con, rows: list[dict]) -> dict:
    noms = {(y["diplome"], y["groupe"]): y["nom"] for v in _by_cod(con).values() for y in v}      # with the accents SIES leaves off
    acads: dict = {}
    for x in rows:
        # an apprenticeship offer the newest map does not carry: one of the map before, or one of SIES's own few
        if x.get("pas_encore") or x.get("stats") and not x["initiale"] and not CS.dans(con, x["cod_aff_form"]):
            continue
        # a formation belongs to the académie of each of its campuses, as in the app's filter (carteHas)
        lieux = {x.get("academie"), *(p[4] for p in (x.get("lieux") or {}).get("points") or [])} - {None, *SANS_PAGE}
        f = None if not x["initiale"] else {
            "cod": x["cod_aff_form"], "diplome": x["diplome"], "groupes": sorted({x["groupe"], x.get("groupe2")} - {None}),
            "etablissement": NV.nom(x.get("etablissement")), "formation": SEO.tidy(x.get("formation") or ""), "statut": x["statut"], "payant": bool(x.get("payant")),
            "villes": [v for v in (SEO.ville_courte(v) for v in [x.get("ville"), *((x.get("lieux") or {}).get("villes") or [])]) if v],
            "nouvelle": bool(x.get("nouvelle")) and x.get("arrivee", "nouvelle") == "nouvelle"}
        for a in lieux:
            y = acads.setdefault(a, {"formations": [], "apprentissage": 0})
            if f is None:
                y["apprentissage"] += 1
            else:
                y["formations"].append(f)
    acads = {a: y for a, y in acads.items() if y["formations"]}
    return {"session": CS.etat(con)["session"], "noms": noms, "acads": acads, "slugs": {slug(acad_label(a)): a for a in acads}}


def _absentes(con) -> dict:
    """{"annee": the latest published campaign, "acads": {académie: its formations of that campaign that were on the map
    before and are not on the newest one}} (owner, 2026-12-31: a lycée still announced two prépas the map had dropped). Left out: the PASS
    and L.AS (the LPS section speaks of them), a formation the map lists under another number, and a licence that a new one of the fold
    « Licences réorganisées » follows. A licence linked only to one that was already beside it on the map before is absent, and said so."""
    liens, annee, out = AV.liens(con), CS._latest(con), {}
    neuves = {x["cod_aff_form"] for x in CA.nouvelles(con) if x.get("arrivee", "nouvelle") == "nouvelle"}
    ailleurs = set(liens["apres"]) | {o for n, (genre, codes) in liens["avant"].items() if genre == "mention" and n in neuves for o in codes}
    # named as on the map before: SIES gives one name to three licences of Toulouse 2, or to five courses of an engineering school
    for cod, a, etab, nom_, ville, contrat in con.execute("""SELECT f.cod_aff_form, f.acad_mies, coalesce(k.etab_nom, f.g_ea_lib_vx),
            coalesce(k.nom_long, f.lib_for_voe_ins), coalesce(k.commune, f.ville_etab), f.contrat_etab FROM core.formation_year f JOIN core.cartographie k ON k.cod_aff_form = f.cod_aff_form AND k.carto_session = ?
            WHERE f.session = ? AND NOT coalesce(f.apprentissage, false) AND list_contains(?, f.cod_aff_form)
            AND NOT list_contains(?, coalesce(f.fili, '')) ORDER BY 1""",
                                                              [CS.etat(con)["session_precedente"], annee, CS.retirees(con), list(LPSP.SANTE_FILI)]).fetchall():
        if cod not in ailleurs:
            out.setdefault(a, []).append({"cod": cod, "etablissement": NV.nom(etab), "formation": SEO.tidy(nom_ or ""), "frais": "",
                                          "villes": [v for v in [SEO.ville_courte(ville)] if v],
                                          "payant": CA.statut_of(contrat) == "prive"})
    sante: dict = {}
    for a, fili, n in con.execute("""SELECT acad_mies, fili, count(DISTINCT cod_aff_form) FROM core.formation_year WHERE session = ? AND list_contains(?, fili)
            AND list_contains(?, cod_aff_form) GROUP BY ALL""", [annee, list(LPSP.SANTE_FILI), CS.retirees(con)]).fetchall():
        sante.setdefault(a, {})[fili] = n
    return {"annee": annee, "sante": sante, "avant": CS.etat(con)["session_precedente"], "acads": out}


def index(con) -> dict | None:
    """Every académie with its formations, read once per warehouse; None while no newest map leads the lists (no page then)."""
    if not CS.etat(con)["actif"]:
        return None
    lire, etag = _couche(con)
    return CA.once(_IDX, (CA._fingerprint(con), etag), lambda: _build(con, lire()))


def url_de(con, a: str | None) -> str | None:
    """The page of an académie, for the pages that name it; None when it has none. The layer is not read for this."""
    return f"/academie/{slug(acad_label(a))}" if a and a not in SANS_PAGE and CS.etat(con)["actif"] else None


def catalogue(con) -> dict | None:
    c = index(con)
    if not c or not c["acads"]:
        return None
    return {"session": c["session"], "academies": sorted(({"nom": nom(a), "slug": s, "url": f"/academie/{s}", "n": len(c["acads"][a]["formations"])}
                                                         for s, a in c["slugs"].items()), key=lambda x: CA.sort_key(x["nom"].removeprefix("Académie ").removeprefix("de ").removeprefix("d'")))}


def sitemap_paths(con) -> list[str]:
    c = catalogue(con)
    return ["/academies"] + [x["url"] for x in c["academies"]] if c else []


def page(con, s: str) -> dict | None:
    if not SLUG.match(s or "") or len(s) > SLUG_MAX:
        return None
    c = index(con)
    a = c["slugs"].get(s) if c else None
    if a is None:
        return None
    k, rows, types = CA.sort_key, c["acads"][a]["formations"], {}
    for f in rows:
        for g in f["groupes"]:
            types.setdefault(f["diplome"], {}).setdefault(g, []).append(f)
    out = []
    for d in sorted(types, key=lambda d: (k(d), d)):
        gs = [{"nom": c["noms"].get((d, g), g), "carte": carte_link(a, d, g), "formations": fs} for g, fs in types[d].items()]
        out.append({"diplome": d, "n": len({f["cod"] for g in gs for f in g["formations"]}), "groupes": sorted(gs, key=lambda g: (k(g["nom"]), g["nom"]))})
    neuves = [f for f in rows if f["nouvelle"] and f["diplome"] != NV.LPS]
    # a licence under a new number whose school already had licences of that discipline (avant.py, « mention »): never said to be there
    # « pour la première fois »; its own page unfolds what existed before
    suite = {x for x, (genre, _) in AV.liens(con)["avant"].items() if genre == "mention"} if neuves else set()
    sig = VIE.signal(con) if neuves else None
    absentes = CA.once(_ABS, CA._fingerprint(con), lambda: _absentes(con))
    par = lambda f: (k(f["villes"][0]) if f["villes"] else "", k(f["etablissement"]), k(f["formation"]), f["cod"])  # noqa: E731
    return {"academie": a, "nom": nom(a), "slug": s, "url": f"/academie/{s}", "session": c["session"], "n": len(rows), "types": out,
            "statuts": {x: sum(f["statut"] == x for f in rows) for x in ("public", "contrat", "prive")}, "carte": carte_link(a),
            "apprentissage": c["acads"][a]["apprentissage"], "app_actif": CS.etat(con)["app_actif"],
            **{cle: [{**f, "frais": frais(a, VIE.frais_mot(sig, f["cod"]))} for f in sorted(neuves, key=par) if (f["cod"] in suite) == dedans]
               for cle, dedans in (("nouvelles", False), ("renumerotees", True))},
            "lps": sum(f["diplome"] == NV.LPS for f in rows), "sante_remplacee": LPSP.sante_remplacee(con),
            "absentes": sorted(absentes["acads"].get(a, []), key=par), "publiees": absentes["annee"], "sante_partie": absentes["sante"].get(a, {}), "carte_avant": absentes["avant"],
            "autres": [x for x in catalogue(con)["academies"] if x["slug"] != s]}


def frais(a: str, mot: str) -> str:
    """The fee badge's words; in Polynésie the amount is in francs CFP and the badge would call it euros: to read on the fiche."""
    return "frais à lire sur la fiche" if a == POLYNESIE and mot else mot


# ------------------------------------------------------------------------- words
def _de(x: str) -> str:
    """« d'Aix-Marseille », « de Lyon »: the app's acadDe, not escaped."""
    return f"d'{x}" if re.match(r"[AEIOUYÀÂÉÈÊÎÔ]", x, re.I) else f"de {x}"


def nom(a: str) -> str:
    return "Polynésie française" if a == POLYNESIE else f"Académie {_de(acad_label(a))}"


def _du_lieu(d: dict) -> str:
    return "de Polynésie française" if d["academie"] == POLYNESIE else f"de l'académie {_de(acad_label(d['academie']))}"


def carte_link(a: str, d: str | None = None, g: str | None = None) -> str:
    """The search page on this académie, apprenticeship left out (and on one diploma): the shared-search address (carteShareRead). The
    place is the app's own label (acadLieu) and the group the PUBLISHED one: another spelling is dropped by the app without a word."""
    from urllib.parse import quote, urlencode
    qs = [("lieu", f"Académie {_de(acad_label(a))}"), ("f_app", "non"), *([("d", d), ("m", f"{d}::{g}")] if d and g else [])]
    return "/#/recherche/" + quote(urlencode(qs), safe="")


def _formations(n: int) -> str:
    return f"{SEO.num(n)} formation{'s' if n > 1 else ''}"


def _compte(n: int) -> str:
    """The same on the page, where the number never ends a line without its word."""
    return _formations(n).replace(" ", "\u00a0")


def title(d: dict) -> str:
    return f"{d['nom']} : {_formations(d['n'])} Parcoursup {d['session']} hors apprentissage | {SEO.SITE}"


def description(d: dict) -> str:
    la = {t["diplome"] for t in d["types"]}
    mots = [m for m, types in FAMILLES if la & set(types)] or ["formations"]
    s = mots[0] if len(mots) == 1 else f"{', '.join(mots[:-1])} et {mots[-1]}"
    return (f"{s[0].upper()}{s[1:]} {_du_lieu(d)} : {_formations(d['n'])} de la carte Parcoursup {d['session']}, hors apprentissage, "
            f"avec leur statut{' et les nouvelles' if d['nouvelles'] else ''}.")


def _payant() -> str:
    """Without the help text of the other pages in a `title`: this page says once, at the top, what « privé payant » means."""
    return f' <span class="badge warnb">{PAID_TXT}</span>'


def _lieu(f: dict) -> str:
    """« Lycée X, Lille », « ISIT, Paris 6e, aussi à Saint-Étienne » (a formation of two towns is on the page of each)."""
    v = f["villes"]
    return SEO.esc(", ".join([f["etablissement"], *v[:1], *([f"aussi à {' et '.join(v[1:])}"] if len(v) > 1 else [])]))


def _ligne(g: dict) -> str:
    fs, e = g["formations"], SEO.esc
    if len(fs) == 1:
        return f'<li><a href="/formation/{e(fs[0]["cod"])}">{e(g["nom"])}</a> <small>{_lieu(fs[0])}</small>{_payant() if fs[0]["payant"] else ""}</li>'
    p = sum(f["payant"] for f in fs)
    dont = f", dont {e(SEO.num(p))} privée{'s' if p > 1 else ''} payante{'s' if p > 1 else ''}" if p else ""
    return f'<li><a href="{e(g["carte"])}">{e(g["nom"])}</a> <small>{e(_compte(len(fs)))}{dont}</small></li>'


def _type(t: dict) -> str:
    e = SEO.esc
    note = '<p class="muted small">Une double licence est rangée dans ses deux disciplines.</p>' if t["diplome"] == "Double licence" else ""
    return (f'<details class="card dp-type"><summary><h2>{e(t["diplome"])}</h2> <span class="muted small">{e(_compte(t["n"]))}</span></summary>'
            f'<ul class="dp-list">{"".join(_ligne(g) for g in t["groupes"])}</ul>{note}</details>')


def _nouvelles(d: dict) -> str:
    n = len(d["nouvelles"])
    texte = (f"Ces {SEO.num(n)} formations figurent pour la première fois sur la carte Parcoursup. Le ministère n'a pas encore publié de chiffres pour elles." if n > 1 else
             "Cette formation figure pour la première fois sur la carte Parcoursup. Le ministère n'a pas encore publié de chiffres pour elle.")
    return _pli(d["nouvelles"], f"Nouvelles sur la carte {d['session']}", texte)


def _renumerotees(d: dict) -> str:
    n = len(d["renumerotees"])
    texte = (f"Ces {SEO.num(n)} licences ont un nouveau numéro sur la carte Parcoursup. " if n > 1 else "Cette licence a un nouveau numéro sur la carte Parcoursup. ") + (
        "Le même établissement proposait déjà des licences dans la même discipline. " + ("Ouvrez-en une pour voir ce qui existait avant." if n > 1 else "Ouvrez-la pour voir ce qui existait avant."))
    return _pli(d["renumerotees"], "Licences réorganisées", texte)


def _absentes_pli(d: dict) -> str:
    """Never « fermée »: the map does not say why a formation is not on it, and a school may still announce it."""
    n = len(d["absentes"])
    texte = (f"Ces {SEO.num(n)} formations étaient sur la carte Parcoursup {d['carte_avant']}. Elles ne sont pas sur celle de {d['session']}. Elles ont pu fermer, "
             "changer de nom ou être réorganisées. Certaines sont peut-être encore annoncées par leur établissement : vérifiez auprès de lui avant de compter dessus." if n > 1 else
             f"Cette formation était sur la carte Parcoursup {d['carte_avant']}. Elle n'est pas sur celle de {d['session']}. Elle a pu fermer, changer de nom ou être "
             "réorganisée. Elle est peut-être encore annoncée par son établissement : vérifiez auprès de lui avant de compter dessus.")
    texte += f" Leur page garde les chiffres officiels de {d['publiees']}." if n > 1 else f" Sa page garde les chiffres officiels de {d['publiees']}."
    return _pli(d["absentes"], f"Absentes de la carte {d['session']}", texte, verifier=True)


def _pli(fs: list[dict], titre: str, texte: str, verifier: bool = False) -> str:
    """Formations told one by one, by town: open when they are few. `verifier`: a warning, always folded, never among the page's formations."""
    if not fs:
        return ""
    n, e = len(fs), SEO.esc
    li = "".join(f'<li><a href="/formation/{e(f["cod"])}">{e(SEO.joli(f["formation"]))}</a> <small>{_lieu(f)}</small>'
                 f'{_payant() if f["payant"] else f" <small>· {e(f["frais"])}</small>" if f["frais"] else ""}</li>' for f in fs)
    return (f'<details class="card dp-type dp-neuves{" dp-absentes" if verifier else ""}"{" open" if n <= OUVERTES and not verifier else ""}><summary><h2>{e(titre)}</h2> '
            f'{"<span class=\"badge warnb\">à vérifier</span> " if verifier else ""}<span class="muted small">{e(_compte(n))}, par ville</span></summary>'
            f'<p{" class=\"warn\"" if verifier else ""}>{e(texte)}</p><ul>{li}</ul></details>')


def _sante_partie(d: dict) -> str:
    """Owner, 31 December 2026: an académie whose PASS and L.AS all left the map and that has no LPS on it (Rennes, Strasbourg, Guadeloupe, Mayotte).
    Its title names the studies: the nursing schools are still on the map, under « Études de santé »."""
    p = d["sante_partie"]
    n = sum(p.values())
    if not n or not d["sante_remplacee"]:
        return ""
    quoi = " et ".join(m for f, m in (("PASS", "PASS"), ("Licence_Las", "L.AS")) if p.get(f))
    compte, aucune = (f"{SEO.num(n)} formations {quoi}", "Aucune n'est") if n > 1 else (f"une formation {quoi}", "Elle n'est pas")
    texte = (f"En {d['publiees']}, cette académie comptait {compte}. {aucune} sur la carte Parcoursup {d['session']}, où l'académie n'a pas non plus de "
             "Licence Portail Santé (LPS). Demandez à votre université comment entrer dans ces études.")
    return f'<section class="card dp-sante"><h2>Médecine, pharmacie, dentaire, sage-femme <span class="badge warnb">à vérifier</span></h2><p class="warn">{SEO.esc(texte)}</p></section>'


def _lps(d: dict) -> str:
    """The LPS have their own page, with Parcoursup's rules."""
    n = d["lps"]
    if not n:
        return _sante_partie(d)
    quoi = f"{SEO.num(n)} Licences Portail Santé (LPS)" if n > 1 else "Une Licence Portail Santé (LPS)"
    suite = ("remplacent" if n > 1 else "remplace") + " ici le PASS et les L.AS." if d["sante_remplacee"] else ("figurent" if n > 1 else "figure") + " sur cette carte."
    return f'<section class="card"><h2>Licence Portail Santé</h2><p>{SEO.esc(quoi)} {suite} <a href="/lps">Voir la liste et les règles</a></p></section>'


def source_url() -> str:
    """The map's page on the ministry's portal, from its line of the source register."""
    s = next(x for x in SRC.SOURCES if x["key"] == "cartographie")
    from .config import DATASETS
    jeu = next(x for x in DATASETS if x.key == s["datasets"][0]).ods_ids[0]
    return s["url"] or f"https://data.enseignementsup-recherche.gouv.fr/explore/dataset/{jeu}/"


def body(d: dict) -> str:
    e, num, an = SEO.esc, SEO.num, SEO.esc(d["session"])
    ici = "en Polynésie française" if d["academie"] == POLYNESIE else "dans cette académie"
    a, s = d["apprentissage"], d["statuts"]
    app = "" if not a else (f"<p>{e(num(a))} autre{'s' if a > 1 else ''} offre{'s' if a > 1 else ''} se {'font' if a > 1 else 'fait'} en apprentissage seulement."
                            f"{'' if d['app_actif'] else ' Les CFA en ajoutent encore au fil des mois.'}</p>")
    tile = lambda label, n: (f'<div class="sum-tile"><span class="sum-label">{label}</span><span class="sum-value">{e(num(n))}</span>'   # noqa: E731
                             f'<span class="sum-note">formation{"s" if n > 1 else ""}</span></div>')
    tiles = tile("Établissements publics", s["public"]) + tile("Privés sous contrat avec l'État / EESC", s["contrat"]) + tile("Privés payants", s["prive"])
    paye = '<p class="small">Un établissement « privé payant » demande des frais de scolarité. Vérifiez-les sur la fiche Parcoursup.</p>' if s["prive"] else ""
    cio = next(x for x in AIDE.SERVICES if x["id"] == "cio")
    return f"""<article class="seo dp" data-seo="academie" data-key="{e(d['slug'])}">
<section class="card"><p class="small"><a class="lien-seul" href="/academies">Toutes les académies</a></p>
<h1>{e(d['nom'])}\u00a0: les formations Parcoursup {an}</h1>
<p>{e(_compte(d['n']))} de la carte Parcoursup {an} se {'trouvent' if d['n'] > 1 else 'trouve'} {ici}, hors apprentissage.{' Elles sont rangées par type de diplôme, puis par ordre alphabétique.' if d['n'] > 1 else ''}</p>
{app}
<p><a class="btnlink primary" href="{e(d['carte'])}">Voir ces formations sur la carte</a></p>
<p class="small muted">Cette page ne donne aucun taux d'accès. Ouvrez une formation pour lire ses chiffres officiels, quand le ministère en publie.</p></section>
<section class="card summary"><h2>Publics et privés</h2><div class="sum-grid">{tiles}</div>{paye}</section>
<h2>Les diplômes proposés</h2>
{''.join(_type(t) for t in d['types'])}
{_nouvelles(d)}
{_renumerotees(d)}
{_lps(d)}
{_absentes_pli(d)}
<section class="card"><h2>Pour aller plus loin</h2><ul class="liens-desc">
<li>Les portes ouvertes se cherchent par ville ou par département. <a href="/portes-ouvertes">Voir les portes ouvertes</a></li>
<li>Un centre d'information et d'orientation (CIO) vous reçoit gratuitement. <a href="{e(cio['url'])}" rel="noopener">{e(cio['lien'])}</a></li>
<li>Pour comparer un diplôme dans toute la France, ouvrez <a href="/diplomes">la liste des diplômes</a>.</li></ul>
<p class="muted small">Source : <a href="{e(source_url())}" rel="noopener">carte des formations Parcoursup {an}</a>. Les nombres de formations sont comptés par SupCompass. La fiche Parcoursup fait foi.</p></section>
<details class="card dp-type dp-autres"><summary><h2>Les autres académies</h2> <span class="muted small">{len(d['autres'])} pages</span></summary><ul class="dp-list">{''.join(f'<li><a href="{e(x["url"])}">{e(x["nom"])}</a></li>' for x in d['autres'])}</ul></details>
</article>"""


def ld(d: dict, page_url: str, base: str) -> dict:
    fil = [("Toutes les académies", f"{base}/academies"), (d["nom"], page_url)]
    return {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": f"{d['nom']} : les formations Parcoursup {d['session']}", "description": description(d), "url": page_url,
         "inLanguage": "fr", "isPartOf": {"@type": "WebSite", "name": SEO.SITE, "url": base + "/"}},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(fil)]}]}


def index_title(c: dict) -> str:
    return f"Les formations Parcoursup {c['session']} par académie | {SEO.SITE}"


def index_description(c: dict) -> str:
    return (f"Licences, BUT, BTS, classes prépas et écoles près de chez vous : les formations de la carte Parcoursup {c['session']}, "
            "hors apprentissage, académie par académie.")


def index_body(c: dict) -> str:
    e = SEO.esc
    li = "".join(f'<li><a href="{e(x["url"])}">{e(x["nom"])}</a> <span class="muted small">{e(_compte(x["n"]))}</span></li>' for x in c["academies"])
    return f"""<article class="seo dp" data-seo="academies">
<section class="card"><h1>Les formations Parcoursup par académie</h1>
<p>Choisissez votre académie : chaque page liste ses formations de la carte Parcoursup {e(c['session'])}. Les nombres sont comptés hors apprentissage.</p>
<ul class="dp-list">{li}</ul></section>
</article>"""
