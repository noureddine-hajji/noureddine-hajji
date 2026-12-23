"""One page per diploma (owner, 2026-12-05): « Licence Économie et gestion », « BTS Management commercial opérationnel »…

Every formation of the latest SIES campaign that the search page lists under one (type of diploma, mention group), on one page
indexable by a search engine, with its PUBLISHED figures side by side (official access rate, places, admits). The groups are the
search page's own (`carte.diplome_of`, `carte.groupes_of`, read from the map layer): a double licence is listed under each of its
two disciplines, exactly as in the mention filter. Rows are ordered by académie, town, establishment, never by a figure. The one
computed number (the median of the official rates) is labelled as SupCompass's calculation. Never a chance of admission.

The page is rendered ONCE, here: the server's indexable page (/diplome/<type>/<mention>) and the app (#/diplome/…, through
/api/diplome/…) print the same HTML.
"""
from __future__ import annotations

import gzip
import json
import re
import statistics
import unicodedata
from collections import Counter

from . import carte as CA
from . import carte_suivie as CS
from . import glossary as GL
from . import seo as SEO

ACAD_LABEL = {"Besancon": "Besançon", "Etranger": "Étranger"}       # = app.js ACAD_LABEL (red team DP7)
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SLUG_MAX = 120
INDEX_MIN = 2              # a page of one formation repeats that formation's own page: kept, not indexed, not in the sitemap
STATUT = {"public": "Public", "contrat": "Privé sous contrat", "prive": "Privé payant", "prive_app": "Privé (apprentissage)"}
NOTE = ("Taux d'accès officiel, places et admis : chiffres publiés par le ministère (SIES) pour la campagne {s}. "
        "Le taux médian est un calcul SupCompass sur ces taux officiels. Les offres en apprentissage seules sont sur la carte.")
_CAT: dict = {}


def acad_label(a: str | None) -> str:
    return ACAD_LABEL.get(a or "", a or "")


def acad_de(a: str | None) -> str:
    """« d'Aix-Marseille », « de Lyon »: the app's acadDe (escaped)."""
    lab = acad_label(a)
    return f"d'{SEO.esc(lab)}" if re.match(r"[AEIOUYÀÂÉÈÊÎÔ]", lab, re.I) else f"de {SEO.esc(lab)}"


def slug(label: str) -> str:
    """Accents, case and punctuation off: « Économie et gestion » -> « economie-et-gestion »."""
    s = unicodedata.normalize("NFKD", label or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:SLUG_MAX].strip("-") or "sans-titre"


def _rows(con) -> tuple[dict, int]:
    """{(type, group): [layer rows]} of the latest SIES campaign (apprenticeship-only offers left out: no SIES figure)."""
    by_dip, session, _ = CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))
    out: dict = {}
    for d, rows in by_dip.items():
        for x in rows:
            if not x.get("stats"):
                continue
            for g in [x["groupe"]] + ([x["groupe2"]] if x.get("groupe2") else []):
                out.setdefault((d, g), []).append(x)
    return out, session


def _unique(labels: list[str]) -> dict:
    """{label: slug}, two labels with one slug told apart by « -2 », « -3 » in French order (none in 2025)."""
    seen: dict = {}
    out = {}
    for lab in sorted(labels, key=lambda x: (CA.sort_key(x), x)):
        s = slug(lab)
        n = seen.get(s, 0) + 1
        seen[s] = n
        out[lab] = s if n == 1 else f"{s}-{n}"[:SLUG_MAX]
    return out


# owner, 2026-12-05: SIES writes capitals without their accent (« Economie et gestion », « Etudes culturelles »). The names a page
# PRINTS put it back by ONE fixed rule, display only (keys, slugs and the map link keep the published label): a word's unaccented
# capital takes the accent its lowercase form carries in the campaign's own labels, when that accented form is written MORE often
# there than the unaccented one (« économie » vs « economie »). Format only: never another word, never a letter but the first.
WORD = re.compile(r"[^\W\d_]+")
CAPS = "ÉÈÊËÀÂÎÏÔÛÙÇ"


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _words(groups: dict) -> Counter:
    """Every word of the latest campaign's labels (formation title, mention, group, type), each formation counted once."""
    seen, out = set(), Counter()
    for (d, g), rows in groups.items():
        for x in rows:
            if x["cod_aff_form"] in seen:
                continue
            seen.add(x["cod_aff_form"])
            for t in (x.get("formation"), x.get("mention"), x.get("groupe"), x.get("groupe2"), d):
                out.update(WORD.findall(t or ""))
    return out


def accents(label: str, words: Counter) -> str:
    def one(m):
        w = m.group(0)
        if not w[0].isupper() or _fold(w[0]) != w[0]:
            return w
        bare, best = words[w.lower()], None
        for c in CAPS:
            if _fold(c) == w[0] and words[c.lower() + w[1:].lower()] > max(bare, words[best.lower() + w[1:].lower()] if best else 0):
                best = c
        return best + w[1:] if best else w
    return WORD.sub(one, label)


def _nouvelles(con) -> dict:
    """{(type, group): how many new formations of the newest Parcoursup map} (PR 288): no figure yet, so counted, not listed."""
    out: Counter = Counter()
    for d, rows in CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0].items():
        for x in rows:
            if x.get("nouvelle"):
                out.update({(d, g) for g in (x["groupe"], x.get("groupe2")) if g})
    return dict(out)


def _build(con) -> dict:
    groups, session = _rows(con)
    e = CS.etat(con)
    words = _words(groups)
    tslug = _unique(sorted({d for d, _ in groups}))
    pages = {}
    for d in tslug:
        gslug = _unique(sorted({g for t, g in groups if t == d}))
        for g, gs in gslug.items():
            pages[(tslug[d], gs)] = {"diplome": d, "groupe": g, "dnom": accents(d, words), "nom": accents(g, words),
                                     "slug": (tslug[d], gs), "n": len(groups[(d, g)])}
    figures = {c: dict(zip(("acc_tot", "nb_voe_pp"), r)) for c, *r in con.execute(
        "SELECT cod_aff_form, acc_tot, nb_voe_pp FROM core.formation_year WHERE session = ?", [session]).fetchall()}
    by_label = {(p["diplome"], p["groupe"]): k for k, p in pages.items()}
    by_cod: dict = {}
    for (d, g), rows in sorted(groups.items(), key=lambda kv: (CA.sort_key(kv[0][1]), kv[0][1])):
        for x in rows:
            p = pages[by_label[(d, g)]]
            by_cod.setdefault(x["cod_aff_form"], []).append({"diplome": d, "groupe": g, "nom": p["nom"], "url": url(*p["slug"])})
    return {"session": session, "carte_annee": e["session"] if e["actif"] else None, "nouvelles": _nouvelles(con), "pages": pages, "groups": groups, "figures": figures, "by_label": by_label, "by_cod": by_cod}


def _cat(con) -> dict:
    return CA.once(_CAT, CA._fingerprint(con), lambda: _build(con))


def url(t: str, g: str) -> str:
    return f"/diplome/{t}/{g}"


def catalogue(con) -> dict:
    """Every page: its type, group, address and number of formations, types and groups in French order."""
    c = _cat(con)
    types: dict = {}
    cods: dict = {}
    for (d, g), rows in c["groups"].items():
        cods.setdefault(d, set()).update(x["cod_aff_form"] for x in rows)     # a double licence counted once in its type
    for p in c["pages"].values():
        types.setdefault(p["diplome"], []).append({"groupe": p["groupe"], "nom": p["nom"], "url": url(*p["slug"]), "n": p["n"],
                                                   "dnom": p["dnom"]})
    return {"session": c["session"], "types": [
        {"diplome": d, "dnom": gs[0]["dnom"], "n": len(cods[d]),
         "groupes": sorted(gs, key=lambda x: (CA.sort_key(x["groupe"]), x["groupe"]))}
        for d, gs in sorted(types.items(), key=lambda kv: (CA.sort_key(kv[0]), kv[0]))]}


def pages_api(con) -> list[dict]:
    """What the search page needs to name a diploma page (owner, 2026-12-05): the pages of >= INDEX_MIN formations, keyed by the
    map layer's own (type, group) labels, with the printed name and the count."""
    return [{"diplome": p["diplome"], "groupe": p["groupe"], "nom": name(p), "url": url(*p["slug"]), "n": p["n"]}
            for p in sorted(_cat(con)["pages"].values(), key=lambda p: (CA.sort_key(p["diplome"]), CA.sort_key(p["groupe"]), p["groupe"]))
            if p["n"] >= INDEX_MIN]


def sitemap_paths(con) -> list[str]:
    return ["/diplomes"] + sorted(url(*k) for k, p in _cat(con)["pages"].items() if p["n"] >= INDEX_MIN)


# The first fiche of a server just started rebuilt the whole map layer (~4 s) only to print these links: the build stores them with
# the layer's answers, under the same stamp (precomp.CORPS). Another warehouse, or no stored links: built as before.
FICHE = "diplomes_fiche"
_FICHE: dict = {}


def fiche_json(con) -> bytes:
    from . import precomp as PC
    return PC.json_bytes(_cat(con)["by_cod"], sort_keys=True)


def _by_cod(con) -> dict:
    from . import precomp as PC
    st = PC.stored(con, FICHE)
    if st is None:
        return _cat(con)["by_cod"]
    return CA.once(_FICHE, (CA._fingerprint(con), st["etag"]), lambda: json.loads(gzip.decompress(st["gzip"])))


def for_formation(con, cod: str) -> list[dict]:
    """The page(s) a formation of the latest campaign is listed on (two for a double licence)."""
    return [dict(x) for x in _by_cod(con).get(cod, [])]


def _row_key(x: dict) -> tuple:
    return (CA.sort_key(acad_label(x.get("academie"))), CA.sort_key(x.get("ville") or ""), CA.sort_key(x.get("etablissement") or ""),
            x["cod_aff_form"])


def _voisins(c: dict, d: str, g: str) -> list[dict]:
    """Licence, L.AS and double licence pages of the same discipline (the double licence's spelling, `carte._dl_discipline`)."""
    fam = ("Licence", "Licence Accès Santé (L.AS)", "Double licence")
    if d not in fam:
        return []
    k = CA._dl_discipline(g)
    out = [{"diplome": t, "groupe": h, "dnom": c["pages"][c["by_label"][(t, h)]]["dnom"], "nom": c["pages"][c["by_label"][(t, h)]]["nom"],
            "url": url(*c["by_label"][(t, h)]), "n": len(c["groups"][(t, h)])}
           for (t, h) in c["groups"] if t in fam and (t, h) != (d, g) and CA._dl_discipline(h) == k]
    return sorted(out, key=lambda x: (fam.index(x["diplome"]), CA.sort_key(x["groupe"])))


def page(con, t: str, g: str) -> dict | None:
    if not (SLUG.match(t or "") and SLUG.match(g or "")) or len(t) > SLUG_MAX or len(g) > SLUG_MAX:
        return None
    c = _cat(con)
    p = c["pages"].get((t, g))
    if p is None:
        return None
    d, grp = p["diplome"], p["groupe"]
    rows = []
    for x in sorted(c["groups"][(d, grp)], key=_row_key):
        fig = c["figures"].get(x["cod_aff_form"], {})
        rows.append({"cod": x["cod_aff_form"], "etablissement": SEO.tidy(x.get("etablissement") or ""), "ville": SEO.tidy(x.get("ville") or ""),
                     "academie": x.get("academie"), "formation": SEO.tidy(x.get("formation") or ""), "statut": x["statut"],
                     "payant": bool(x.get("payant")), "selective": x.get("select_form") == "formation sélective",
                     "taux": x.get("taux_acces_ens"), "places": x.get("capa_fin"), "admis": fig.get("acc_tot"),
                     "precision": x.get("precision")})
    rates = [r["taux"] for r in rows if r["taux"] is not None]
    places = [r["places"] for r in rows if r["places"] is not None]
    return {"diplome": d, "groupe": grp, "dnom": p["dnom"], "nom": p["nom"], "slug": [t, g], "url": url(t, g), "session": c["session"], "formations": rows,
            "carte_annee": c["carte_annee"], "nouvelles": c["nouvelles"].get((d, grp), 0),
            "n": len(rows), "academies": len({r["academie"] for r in rows if r["academie"]}),
            "places": sum(places) if places else None, "places_n": len(places), "selectives": sum(r["selective"] for r in rows),
            "payants": sum(r["payant"] for r in rows), "taux_median": statistics.median(rates) if rates else None, "taux_n": len(rates),
            "indexable": len(rows) >= INDEX_MIN, "voisins": _voisins(c, d, grp), "carte": carte_link(d, grp)}


def carte_link(d: str, g: str) -> str:
    """The search page with this type and mention group ticked (the shared-search link the page reads: carteShareRead)."""
    from urllib.parse import quote, urlencode
    return "/#/recherche/" + quote(urlencode([("d", d), ("m", f"{d}::{g}")]), safe="")


# ------------------------------------------------------------------------- rendering (one source: server page and app)
def name(d: dict) -> str:
    """« Licence · Économie et gestion »: the type, then the group (a group already naming its type is not repeated), with the
    accents SIES leaves off its capitals (`accents`)."""
    t, g = d.get("dnom", d["diplome"]), d.get("nom", d["groupe"])
    return g if CA.sort_key(g).startswith(CA.sort_key(t)) else f"{t} · {g}"


def title(d: dict) -> str:
    return f"{name(d)} : les {SEO.num(d['n'])} formations Parcoursup {d['session']} | {SEO.SITE}"


def description(d: dict) -> str:
    s = (f"{name(d)} : {SEO.num(d['n'])} formations dans {SEO.num(d['academies'])} académies, leur taux d'accès officiel {d['session']}, "
         "leurs places et leurs admis côte à côte. Des résultats des campagnes passées, pas des chances d'admission.")
    return s if len(s) <= 300 else s[:299].rstrip() + "…"


PAID_TXT = "privé payant"                                            # = app.js PAID_TXT / PAID_HELP (red team DP7)
PAID_HELP = ("Établissement privé hors contrat ou d'enseignement supérieur privé : des frais de scolarité sont demandés. "
             "Vérifiez-les sur la fiche Parcoursup.")


def _plain(label: str, d: dict) -> bool:
    """The formation's title is only the diploma's name (« Licence - Economie et gestion »): not repeated under each row."""
    k = CA.sort_key(label)
    return k in (CA.sort_key(f"{d['diplome']} - {d['groupe']}"), CA.sort_key(d["groupe"]), CA.sort_key(name(d)))


def _statut_html(r: dict) -> str:
    if r["payant"]:
        return f'<span class="badge warnb" title="{SEO.esc(PAID_HELP)}">{PAID_TXT}</span>'
    return SEO.esc(STATUT.get(r["statut"], ""))


def _intro(d: dict) -> str:
    """What the page lists. From the 2027 map on (owner, 2026-12-22): the formations still on it; its new ones are counted."""
    y, n = d.get("carte_annee"), d.get("nouvelles") or 0
    if not y:
        return f"<p>Toutes les formations de ce diplôme sur Parcoursup en {SEO.esc(d['session'])}, avec leurs chiffres officiels côte à côte.</p>"
    more = "" if not n else (f"<p>{SEO.esc(SEO.num(n))} nouvelle{'s' if n > 1 else ''} formation{'s' if n > 1 else ''} de la carte {SEO.esc(y)} "
                             f"{"ne sont" if n > 1 else "n'est"} pas dans ce tableau, faute de chiffres passés. "
                             f"Vous {'les' if n > 1 else 'la'} trouverez sur la carte.</p>")
    return (f"<p>Les formations de ce diplôme présentes sur la carte Parcoursup {SEO.esc(y)}, avec leurs chiffres officiels "
            f"{SEO.esc(d['session'])} côte à côte.</p>{more}")


def body(d: dict) -> str:
    e, num, pct = SEO.esc, SEO.num, SEO.pct
    heads = ["Formation", "Ville", "Statut", "Taux d'accès officiel", "Places", "Admis"]
    acad, parts = None, []
    seen: dict = {}
    for r in d["formations"]:
        k = (r["etablissement"], r["ville"], r["formation"], r.get("precision"))
        seen[k] = seen.get(k, 0) + 1
    for r in d["formations"]:
        if r["academie"] != acad:
            acad = r["academie"]
            parts.append(f'<tr class="dp-acad"><th colspan="6" scope="colgroup">{f"Académie {acad_de(acad)}" if acad else "Académie non publiée"}</th></tr>')
        # what tells two formations of one establishment apart: the formation's own title when it says more than the page's name,
        # then the parts of it the title does not print (planb.complement_fiche, the search card's line)
        lib = None if _plain(r["formation"], d) else r["formation"]
        pr = r.get("precision")
        extra = [x for x in (lib, pr if pr and not (lib and CA.sort_key(pr) in CA.sort_key(lib)) else None) if x]
        if seen[(r["etablissement"], r["ville"], r["formation"], r.get("precision"))] > 1:    # SIES prints the same words twice
            extra.append(f"n° Parcoursup {r['cod']}")
        prec = "".join(f'<span class="dp-lib muted small">{e(x)}</span>' for x in extra)
        sel = "" if r["selective"] else '<span class="muted small"> (non sélective)</span>'
        cells = [f'<a href="/formation/{e(r["cod"])}">{e(r["etablissement"])}</a>{prec}{sel}', e(r["ville"]), _statut_html(r),
                 e(pct(r["taux"])) if r["taux"] is not None else "non publié", e(num(r["places"])), e(num(r["admis"]))]
        parts.append("<tr>" + "".join(f'<td{" class=\"num\"" if i >= 3 else ""} data-label="{e(heads[i])}">{v}</td>'
                                      for i, v in enumerate(cells)) + "</tr>")
    head = "".join(f'<th scope="col"{" class=\"num\"" if i >= 3 else ""}>{e(h)}</th>' for i, h in enumerate(heads))
    table = (f'<div class="scroll"><table class="stack dp-table"><caption class="sr-only">Formations {e(name(d))}, par académie</caption>'
             f'<tr class="stack-head">{head}</tr>{"".join(parts)}</table></div>')
    tile = lambda label, value, note: (f'<div class="sum-tile"><span class="sum-label">{label}</span>'   # noqa: E731
                                       f'<span class="sum-value">{value}</span><span class="sum-note">{note}</span></div>')
    places = e(num(d["places"])) if d["places"] is not None else "—"
    pl_note = "places offertes" + ("" if d["places_n"] == d["n"] else f" (publiées pour {e(num(d['places_n']))} formations)")
    med = e(pct(d["taux_median"])) if d["taux_median"] is not None else "—"
    tiles = (tile("Formations", e(num(d["n"])), f"dans {e(num(d['academies']))} académie{'s' if d['academies'] > 1 else ''}")
             + tile(f"Places {e(d['session'])}", places, pl_note)
             + tile("Taux d'accès médian", med, "la moitié des formations sont au-dessus, la moitié en dessous (calcul SupCompass)"))
    paid = (f'<p class="small">{e(num(d["payants"]))} formation{"s" if d["payants"] > 1 else ""} d\'établissements privés payants '
            f'(marquée{"s" if d["payants"] > 1 else ""} « privé payant »).</p>') if d["payants"] else ""
    vois = "".join(f'<li><a href="{e(v["url"])}">{e(name(v))}</a> ({e(num(v["n"]))} formation{"s" if v["n"] > 1 else ""})</li>'
                   for v in d["voisins"])
    vois_html = f'<section class="card"><h2>Dans la même discipline</h2><ul>{vois}</ul></section>' if vois else ""
    return f"""<article class="seo dp" data-seo="diplome" data-key="{e(d['slug'][0])}/{e(d['slug'][1])}">
<section class="card"><p class="small"><a href="/diplomes">Tous les diplômes</a> › {e(d.get('dnom', d['diplome']))}</p>
<h1>{e(name(d))}</h1>
{_intro(d)}
<p class="small"><strong>{e(SEO.CAVEAT)}</strong> Taux d'accès officiel : {e(GL.GLOSSARY["taux_acces"][1])}</p>
<p><a class="btnlink primary" href="{e(d['carte'])}">Voir sur la carte et filtrer</a></p></section>
<section class="card summary" aria-label="L'essentiel"><h2>L'essentiel · campagne {e(d['session'])}</h2><div class="sum-grid">{tiles}</div>{paid}</section>
<section class="card"><h2>Les {e(num(d['n']))} formations, par académie</h2>{table}
<p class="muted small">{e(NOTE.format(s=d['session']))}</p></section>
{vois_html}
</article>"""


def ld(d: dict, page_url: str, base: str) -> dict:
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name(d), "url": page_url, "numberOfItems": d["n"],
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{base}/formation/{r['cod']}",
                                 "name": f"{r['etablissement']} ({r['ville']})"} for i, r in enumerate(d["formations"])]}


def index_title(c: dict) -> str:
    return f"Tous les diplômes de Parcoursup {c['session']} : licences, BTS, BUT, écoles… | {SEO.SITE}"


def index_description(c: dict) -> str:
    n = sum(len(t["groupes"]) for t in c["types"])
    return (f"{SEO.num(n)} diplômes de Parcoursup {c['session']}, chacun avec toutes ses formations et leurs chiffres officiels côte à côte. "
            "Des résultats des campagnes passées, pas des chances d'admission.")


def index_body(c: dict) -> str:
    e, num = SEO.esc, SEO.num
    secs = "".join(
        f'<details class="card dp-type"><summary><h2>{e(t.get("dnom", t["diplome"]))}</h2> <span class="muted small">{e(num(t["n"]))} '
        f'formation{"s" if t["n"] > 1 else ""} · {e(num(len(t["groupes"])))} page{"s" if len(t["groupes"]) > 1 else ""}</span></summary>'
        f'<ul class="dp-list">' + "".join(f'<li><a href="{e(g["url"])}">{e(g.get("nom", g["groupe"]))}</a> <span class="muted small">{e(num(g["n"]))}</span></li>'
                                         for g in t["groupes"]) + "</ul></details>"
        for t in c["types"])
    return f"""<article class="seo dp" data-seo="diplomes">
<section class="card"><h1>Tous les diplômes</h1>
<p>Chaque diplôme de Parcoursup en {e(c['session'])} a sa page : toutes ses formations, en France, avec leurs chiffres officiels côte à côte.</p>
<p class="small">{e(SEO.CAVEAT)} <a href="/#/carte">Chercher une formation sur la carte</a></p></section>
{secs}
</article>"""
