"""Audit 11, PR 8 (owner, 2026-12-25): every Licence Portail Santé of the newest Parcoursup map on one page, by académie.

The LPS replaces the PASS and the L.AS in 2027: no campaign has published a figure for it, so the page holds names, towns, the official
fiche of each and the rules Parcoursup writes, quoted. No rate, no zone, nothing deduced. Red team scripts/redteam_google11.py."""
from __future__ import annotations

from copy import deepcopy

from . import carte as CA
from . import carte_suivie as CS
from . import nouvelle as NV
from . import seo as SEO
from . import tables as TB
from .search import LPS_REMPLACE

# Parcoursup's own sentences, word for word (the same list as app.js LPS_REGLES; TX1 reads them in the stored page)
REGLES = (
    ("Une licence non sélective.", "Non, le nouveau parcours d'accès, licence portail santé (LPS), est une licence non sélective."),
    ("Entrer en santé n'est pas garanti.", "L'inscription en licence portail santé ne garantit pas une admission en études de santé."),
    ("Il faut tout valider.", "vous devez obtenir 60 crédits ECTS et valider le bloc santé et le bloc disciplinaire, sans compensation possible."),
    ("Le classement final ne lit que la santé.", "les étudiants des différentes disciplines sont ensuite interclassés à partir des notes obtenues dans le bloc santé uniquement."),
    ("Première année validée sans être admis en santé : votre discipline continue.", "Vous avez validé votre première année de LPS : vous pouvez poursuivre en deuxième année de licence (L2) dans la discipline que vous avez étudiée et vous pourrez éventuellement présenter une seconde candidature aux études de santé à la fin de cette L2."),
    ("Redoubler ne permet pas de retenter tout de suite.", "vous ne pourrez pas candidater aux études de santé à l'issue de votre année de redoublement."),
)


# here and not in carte_suivie.py, whose text dates the stored search index (search.INDEX_VERSION)
# owner, 2026-12-22 (their sentence) and 2026-12-27: the PASS and the L.AS leave Parcoursup, the Licence Portail Santé replaces them
SANTE_FILI = ("PASS", "Licence_Las")
SANTE_TYPES = ("pass", "licence l as")          # their two rows of « Où je me situe » (core.taxonomy_rule.spe_type_key)


def sante_remplacee(con) -> bool:
    """The newest map leads the lists, holds Licences Portail Santé and none of the latest campaign's PASS and L.AS: only then does
    a page say that the one replaces the others. One PASS still on the map = the ordinary lists, never a sentence it contradicts."""
    if not CS.etat(con)["actif"]:
        return False

    def build():
        n, reste = con.execute("""SELECT count(*), count(*) FILTER (WHERE cod_aff_form IN (SELECT cod_aff_form FROM core.carto_nouvelle))
            FROM (SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? AND list_contains(?, fili))""",
                               [CS._latest(con), list(SANTE_FILI)]).fetchone()
        lps = con.execute("SELECT count(*) FROM core.carto_nouvelle WHERE nom_long LIKE 'Licence Portail Santé%' AND NOT coalesce(apprentissage, false)").fetchone()[0]
        return bool(n and lps and not reste)
    return TB.kept(CS._KEPT, con, "sante", build)


_LIGNES: dict = {}


def lignes(con) -> list[dict]:
    """The LPS of the newest map, by académie, town, establishment. Read once per warehouse (the page, its JSON twin and the sitemap
    ask it at every request, about a second each), one stamp for the whole list; the caller gets its own copy."""
    return deepcopy(TB.kept(_LIGNES, con, "lps", TB.reponse_unique(lambda: _lignes(con))))


def _lignes(con) -> list[dict]:
    from .diplomes import acad_label
    from . import vie as VIE
    sig = VIE.signal(con)                                  # the fee its fiche prints, in the words of the page's badge
    rows = [{**NV.vue(con, c), "frais": VIE.frais_mot(sig, c)} for c, x in NV.par_code(con).items() if x["diplome"] == NV.LPS]
    k = CA.sort_key
    return sorted(rows, key=lambda x: (k(acad_label(x["academie"])), k(x["ville"] or ""), k(x["etablissement"]), k(x["formation"]), x["cod_aff_form"]))


def discipline(n: dict) -> str:
    """« Licence Portail Santé - Sciences de la vie » -> « Sciences de la vie »."""
    f = SEO.tidy(n["formation"])
    return f.split(" - ", 1)[1] if " - " in f else f


def regles_html() -> str:
    li = "".join(f"<li><strong>{SEO.esc(a)}</strong> « {SEO.esc(b)} »</li>" for a, b in REGLES)
    return (f'<section class="card"><h2>La Licence Portail Santé en {len(REGLES)} règles</h2><ol class="small">{li}</ol>'
            f'<p class="small muted">Source : <a href="{SEO.LPS_URL}" rel="noopener">la page officielle de Parcoursup</a>, citée mot pour mot.</p></section>')


def title(ls: list[dict]) -> str:
    return f"Licence Portail Santé (LPS) {ls[0]['session_carte']} : la liste par académie | {SEO.SITE}"


def description(ls: list[dict]) -> str:
    return (f"Les {SEO.num(len(ls))} Licences Portail Santé de la carte Parcoursup {ls[0]['session_carte']}, par académie et par ville, avec leur discipline "
            "et leur fiche officielle. Elles remplacent le PASS et les L.AS.")


def body(ls: list[dict]) -> str:
    from .diplomes import acad_de
    e, an, acad, out = SEO.esc, ls[0]["session_carte"], None, []
    for n in ls:
        if n["academie"] != acad:
            out += ["</ul></section>"] if acad is not None else []
            acad = n["academie"]
            out.append(f'<section class="card"><h2>Académie {acad_de(acad)}</h2><ul class="small">')
        out.append(f'<li><a href="/formation/{e(n["cod_aff_form"])}">{e(discipline(n))}</a> · {e(n["etablissement"])} · {e(n["ville"])}'
                   f'{" · privé payant" if n["paid"] else ""}{" · " + e(n["frais"]) if n.get("frais") else ""}</li>')
    return (f'<article class="seo" data-seo="lps"><section class="card"><h1>Licence Portail Santé (LPS) {e(an)}</h1>'
            f'<p>{e(LPS_REMPLACE)} Voici les {e(SEO.num(len(ls)))} de la carte Parcoursup {e(an)}, par académie.</p>'
            f'<p class="small muted">Elles sont absentes des derniers chiffres d\'admission du ministère. La fiche Parcoursup fait foi.</p></section>'
            f'{regles_html()}{"".join(out)}</ul></section></article>')


def ld(ls: list[dict], page_url: str, base: str) -> dict:
    return {"@context": "https://schema.org", "@type": "ItemList", "name": f"Licence Portail Santé (LPS) {ls[0]['session_carte']}", "url": page_url,
            "numberOfItems": len(ls), "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{base}/formation/{n['cod_aff_form']}",
                                                           "name": f"{discipline(n)} · {n['etablissement']} ({n['ville']})"} for i, n in enumerate(ls)]}
