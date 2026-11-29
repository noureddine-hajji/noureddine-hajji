"""Owner, 2026-11-17: « Comment on calcule la robustesse 2035 », the method page of the robustesse indicator (robustesse.py for the
jobs, robustesse_formation.py for the formations) and the CHANGELOG of the model versions. One source for the page and the app,
served like the trust pages (legal.py): `/robustesse` (indexable, readable without JavaScript) and `/api/page/robustesse`
(`#/info/robustesse`).

Rules (scripts/redteam_methode.py, redteam_langage.py, redteam_conformite.py): vouvoiement, short sentences, never a chance or a
promise, the weights and thresholds READ from the modules' constants (never typed twice), every model version of the modules in
the changelog, every string escaped.
"""
from __future__ import annotations

import html

from . import robustesse as RJ
from . import robustesse_formation as RF

# every version of the model, newest first: (version, date, what changed). The modules' MODEL_VERSION must be listed.
CHANGELOG = (
    ("2027.3 / 2027.9-f", "28 novembre 2026",
     "Troisième contrôle de l'exposition à l'IA : l'indice du LIFT (HEC Paris), calculé fiche métier par fiche métier. Comme "
     "l'OCDE et l'usage réel, il est comparé à l'OIT par le rang du métier : il peut faire baisser la confiance, jamais changer "
     "le score. La page d'un métier montre aussi l'évolution des embauches en CDI des jeunes depuis 2022, à côté du score."),
    ("2027.8-f", "22 novembre 2026",
     "Les formations se lisent en cinq niveaux, de très robuste à très exposée, parmi les formations Parcoursup : les 10 % les "
     "plus robustes, les 20 % suivants, les 40 % du milieu, puis 20 % et 10 %. Chaque scénario place la formation ; quand ils ne "
     "sont pas d'accord, la page donne les deux niveaux. Le score et le repère dans la filière restent dans le détail du calcul."),
    ("2027.7-f", "20 novembre 2026",
     "Les offres en apprentissage sans fiche Onisep sont lues par la certification RNCP du même intitulé. "
     "Il faut que toutes ses fiches actives visent les mêmes codes métiers. Leurs métiers sont ceux de ces codes : "
     "le lien est moins sûr, la confiance est abaissée et l'offre n'est pas classée dans sa filière."),
    ("2027.6-f", "20 novembre 2026",
     "Une formation sans métiers propres qui mène directement à une formation notée lui emprunte sa note, en le disant : le "
     "Cursus Master en Ingénierie prend celle de la licence de même mention du même établissement, l'année de mise à niveau "
     "hôtellerie-restauration celle du BTS MHR. La confiance est abaissée et ces formations ne sont pas classées dans leur filière."),
    ("2027.5-f", "20 novembre 2026",
     "Les offres en apprentissage sans statistiques reprennent la note de leur diplôme quand toutes les formations de ce diplôme "
     "ont la même. Une vingtaine d'intitulés de BTS sont maintenant reliés à leur fiche Onisep (option renommée, abréviation). "
     "Six métiers sans code reçoivent celui d'une fiche voisine, validé à la main. Les certificats de spécialisation, DEUST, "
     "BPJEPS et titres professionnels sont reliés à leur fiche Onisep par leur intitulé exact."),
    ("2027.4-f", "18 novembre 2026",
     "Seuil revu : une licence est notée par les masters de son université dès qu'au moins un master documenté par l'Onisep "
     "mène à un métier. Sinon, elle est notée sur ses propres métiers, ou à défaut sur ceux de sa famille de formations."),
    ("2027.3-f", "18 novembre 2026",
     "Une licence n'est notée par les masters de son université que s'ils mènent à assez de métiers : au moins deux masters ou "
     "cinq métiers. Sinon, elle est notée sur ses propres métiers, et la page le dit. Un BUT ne lit plus que la fiche RNCP de son "
     "propre parcours."),
    ("2027.2 / 2027.2-f", "17 novembre 2026",
     "Contrôle avec l'usage réel de l'IA (Anthropic Economic Index) : il fait baisser la confiance quand il ne concorde pas avec "
     "l'OIT, sans changer le score. Second repère des formations, parmi toutes les formations."),
    ("2027.1-f", "17 novembre 2026",
     "Première version pour les formations : métiers visés, insertion, diversité des débouchés, compétences transférables."),
    ("2027.1", "17 novembre 2026",
     "Première version pour les métiers : résistance à l'IA et demande d'ici 2035, trois scénarios, contrôles avec l'OCDE et "
     "les compétences vertes (ESCO), repère en trois niveaux."),
)


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def pc(x: float) -> str:
    return f"{round(100 * x):d} %"


# owner, 2026-11-28: what recent studies say, in our words (the register itself is listed under it, as the owner's pack gives it)
SYNTHESE = (
    "Les métiers de bureau, comme la comptabilité, le secrétariat ou l'accueil, sont les plus exposés à l'IA générative.",
    "En France comme aux États-Unis, les embauches de jeunes ont davantage reculé dans les métiers les plus exposés depuis 2022. "
    "Le lien avec l'IA n'est pas prouvé.",
    "Aucune de ces études ne constate de baisse générale de l'emploi à ce jour. L'effet total de l'IA reste incertain.",
    "Être exposé ne veut pas dire être remplacé : l'IA peut aussi aider le travail.",
)


def _https(u: str) -> str | None:
    return u if isinstance(u, str) and u.startswith("https://") and not any(c in u for c in '"<> ') else None


MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def _mois(m: str) -> str:
    y, _, k = str(m or "").partition("-")
    return f"{MOIS[int(k) - 1]} {y}" if k.isdigit() and 1 <= int(k) <= 12 and y.isdigit() else esc(m)


def _corr(x: float) -> str:
    return f"{x:.2f}".replace(".", ",").replace("-", "\u2212")


def _evol(x: float) -> str:
    return f"{'perdu' if x < 0 else 'gagné'} {round(abs(x) * 100)} %"


def _sens(x: float) -> str:
    return f"une {'baisse' if x < 0 else 'hausse'} de {round(abs(x) * 100)} %"


# owner, 2026-11-29: the check of the two exposure measures against the observed hiring of young people, measured at build
# (robustesse.lift_validation); every figure is read, every sentence follows the figures; the decision itself is the owner's
VAL_LIEN, VAL_MIX, VAL_AGE = 0.10, 0.05, 0.10      # Codex (PR 134): a link is weak under VAL_LIEN either way


def validation_html() -> str:
    v = RJ.validation()
    if not v:
        return ""
    j, r = v["jeunes"], v["jeunes_moins_30_49"]
    ic = v.get("ecart_lift_oit_ic95") or [None, None]
    meme = ic[0] is not None and ic[0] <= 0 <= ic[1]
    # the direction of each link: -1 (more exposed, fewer hirings), +1 (more), 0 (weak); Codex (PR 134): a positive or a divergent
    # pair of links is said as such, never as a weak one
    sens = lambda x: -1 if x <= -VAL_LIEN else 1 if x >= VAL_LIEN else 0  # noqa: E731
    so, sl = sens(j["oit"]), sens(j["lift"])
    baisse = so == sl == -1
    best = "LIFT" if abs(j["lift"]) > abs(j["oit"]) else "l'OIT"
    lien = ("Plus une profession est exposée, plus ses embauches de jeunes ont baissé." if baisse else
            "Plus une profession est exposée, plus ses embauches de jeunes ont augmenté." if so == sl == 1 else
            "Le lien entre l'exposition et les embauches des jeunes est faible." if so == sl == 0 else
            "Les deux mesures ne disent pas la même chose sur les embauches des jeunes.")
    chiffres = f"{_corr(j['oit'])} avec l'OIT, {_corr(j['lift'])} avec LIFT, sur une échelle de \u22121 à 1."
    p = [f"Nous avons comparé ces deux mesures aux embauches réelles en CDI des 21-29 ans (Dares, via le LIFT). Période : de "
         f"{_mois(v['reference'])} à {_mois(v['mois'])}, dans {int(v['n_professions'])} professions.",
         lien,
         (f"Elles vont en sens contraire : {chiffres}" if so * sl == -1 else
          f"Ce lien est presque le même avec les deux mesures : {chiffres}" if meme else
          f"Ce lien est plus net avec {best} : {chiffres}"),
         (f"Les mélanger ne fait guère mieux ({_corr(j['mix'])})." if abs(j["mix"]) - max(abs(j["oit"]), abs(j["lift"])) < VAL_MIX
          else f"Les mélanger fait un peu mieux ({_corr(j['mix'])})."),
         f"Les {round(100 * v['part'])} % de professions les plus exposées selon LIFT ont {_evol(v['jeunes_plus_exposes']['lift'])} de "
         f"leurs embauches de jeunes. Les {round(100 * v['part'])} % les moins exposées en ont {_evol(v['jeunes_moins_exposes']['lift'])}.",
         f"Chez les 30-49 ans, c'est {_sens(v['age_30_49_plus_exposes'])} contre {_sens(v['age_30_49_moins_exposes'])}.",
         (("Le recul touche donc tous les âges. Il ressemble plus à la conjoncture de ces métiers qu'à un effet de l'IA sur les débutants."
           if abs(r["oit"]) < VAL_AGE and abs(r["lift"]) < VAL_AGE else
           ("Le recul est plus marqué chez les jeunes que chez les 30-49 ans." if r["lift"] < 0 else
            "Le recul est moins marqué chez les jeunes que chez les 30-49 ans.")) if baisse else
          ("Les jeunes et les 30-49 ans suivent la même tendance." if abs(r["oit"]) < VAL_AGE and abs(r["lift"]) < VAL_AGE
           else "Les jeunes et les 30-49 ans ne suivent pas la même tendance.")),
         "Conclusion retenue en novembre 2026 : LIFT reste un contrôle, il ne change pas le score.",
         "Limites : peu de professions, un seul mois comparé, des embauches et non l'emploi. Un lien ne prouve pas une cause."]
    return "<h3>Notre vérification avec les embauches</h3>\n" + "\n".join(f"<p>{x}</p>" for x in p)


def etudes_html() -> str:
    rows = RJ.etudes()
    if not rows:
        return validation_html()
    items = "".join(
        f"<li>{esc(r['organisme'])}, {esc(r['date'])} : "
        + (f'<a href="{esc(_https(r["url"]))}" rel="noopener">{esc(r["titre"])}</a>' if _https(r["url"]) else esc(r["titre"]))
        + f" ({esc(r['zone'])}). {esc(r['apport'])}.</li>" for r in rows)
    synth = "".join(f"<li>{esc(x)}</li>" for x in SYNTHESE)
    return f"""<h2>Ce que disent les études récentes</h2>
<p>En bref, ce que disent ensemble les études de l'année écoulée :</p>
<ul>
{synth}
</ul>
<p>Ces études ne changent pas le calcul, sauf l'indice du LIFT, utilisé comme contrôle. Elles aident à lire les chiffres.</p>
{validation_html()}
<details class="more-card"><summary>Les {len(rows)} études, de la plus récente à la plus ancienne</summary>
<ul class="small">
{items}
</ul>
<p class="muted small">Liste établie par SupCompass le 28 novembre 2026. Les chiffres cités sont ceux des auteurs.</p></details>"""


def page() -> str:
    lo, hi = pc(RJ.REPERE_SHARE), pc(1 - RJ.REPERE_SHARE)
    # owner, 2026-11-22: the five levels, read from the module's constants (never typed here)
    p1, p2 = RF.ECHELLE_PARTS
    e1, e2, e3 = pc(p1), pc(p2 - p1), pc(1 - 2 * p2)
    versions = "".join(f"<li><strong>{esc(v)}</strong> ({esc(d)}) : {esc(t)}</li>" for v, d, t in CHANGELOG)
    return f"""<h1>Comment on calcule la robustesse 2035</h1>
<p>La robustesse 2035 est une estimation du modèle de SupCompass. Elle dit si un métier, ou les métiers auxquels mène une
formation, devraient garder de la valeur sur le marché du travail entre 2030 et 2035. Ce n'est ni une prévision pour une
personne, ni une promesse d'emploi, ni une chance d'admission.</p>
<h2>Pour un métier</h2>
<ul>
<li>La résistance à l'IA générative compte pour {pc(RJ.W_IA / (RJ.W_IA + RJ.W_DEM))} du score. Elle part de l'exposition des tâches
publiée par l'OIT. Elle tient compte de la part des usages où l'IA aide le travail au lieu de le faire à la place (Anthropic
Economic Index).</li>
<li>La demande d'ici 2035 compte pour {pc(RJ.W_DEM / (RJ.W_IA + RJ.W_DEM))}. Elle réunit les postes à pourvoir selon le Cedefop
({pc(RJ.W_CED)}), selon « Les métiers en 2030 » ({pc(RJ.W_M2030)}) et les recrutements jugés difficiles en 2026 ({pc(RJ.W_BMO)}).</li>
<li>Trois scénarios sont calculés : IA accélérée, central, transition bas-carbone. La page montre le score du milieu, avec
l'écart entre le moins et le plus favorable.</li>
</ul>
<h2>Pour une formation</h2>
<ul>
<li>Les métiers visés comptent pour {pc(RF.W_JOBS)}. Ce sont ceux de la fiche Onisep du diplôme. Pour une licence, ce sont ceux
des masters de la même université, pesés par leurs admis, dès qu'au moins un de ces masters, décrit par l'Onisep, mène à un
métier. Sinon, ce sont les métiers de la licence seule, ou à défaut ceux de sa famille de formations.</li>
<li>L'insertion après le diplôme de sortie compte pour {pc(RF.W_INS)}, quand elle est publiée.</li>
<li>La diversité des débouchés compte pour {pc(RF.W_DIV)}, et les compétences transférables pour {pc(RF.W_COMP)}. Les compétences
viennent de la fiche RNCP du diplôme et du référentiel ROME 4.0 de France Travail.</li>
<li>Un élément absent n'est jamais remplacé par une valeur inventée : le score se calcule sur les autres, et la confiance
baisse.</li>
</ul>
<h2>Ce que la page montre en premier</h2>
<p>Les scores sont proches les uns des autres : un ou deux points d'écart ne veulent rien dire. La page montre donc d'abord un
niveau, jamais le score. Pour un métier, c'est un repère en trois niveaux : parmi les {lo} les plus robustes, dans la moyenne, ou
parmi les {lo} les moins robustes des métiers estimés.</p>
<p>Pour une formation, c'est un niveau parmi cinq. Il la situe parmi les formations Parcoursup notées sur les métiers visés et
leur diversité.</p>
<ul>
<li>Très robuste : les {e1} les plus robustes.</li>
<li>Robuste : les {e2} suivantes.</li>
<li>Dans la moyenne : les {e3} du milieu.</li>
<li>Plus exposée : les {e2} suivantes.</li>
<li>Très exposée : les {e1} les plus exposées aux changements.</li>
</ul>
<p>Chacun des trois scénarios place la formation. Quand ils ne la placent pas au même niveau, la page donne les deux niveaux,
par exemple « entre robuste et dans la moyenne ». Le score, le repère dans la filière et le repère parmi toutes les formations
restent dans « Détail du calcul ».</p>
<p>Quand les formations d'une filière mènent toutes aux mêmes métiers, elles ne sont pas classées entre elles. Quand les métiers
comptés arrivent après d'autres études, la page le dit.</p>
<h2>La confiance</h2>
<p>La confiance est la plus faible de quatre mesures : la fraîcheur des sources, la part de liens observés, l'accord entre les
sources et la part des éléments présents. En dessous de {esc(str(RJ.CONF_LOW).replace(".", ","))} sur 1, la page dit « données
insuffisantes » et ne montre aucun chiffre.</p>
<p>Trois contrôles ne changent jamais le score. La mesure de l'OCDE, l'usage réel de l'IA et l'indice du LIFT (HEC Paris) sont
comparés à l'OIT par le rang du métier. Au-delà de {round(100 * RJ.RANK_GAP)} points d'écart entre les deux places, la confiance
baisse, sans descendre sous {esc(str(RJ.RANK_FLOOR).replace(".", ","))}.</p>
<p>L'indice du LIFT a ses limites. Les notes ont été données par un modèle d'IA, pas par des experts des métiers. Elles décrivent
ce que l'IA savait faire en avril 2026. Seuls les salariés sont comptés.</p>
<h2>Les embauches des jeunes</h2>
<p>La page d'un métier montre aussi l'évolution des embauches en CDI des 21-29 ans depuis novembre 2022, dans la profession du
métier. Ce chiffre vient de la Dares, publié par le LIFT. Il n'entre pas dans le score : c'est un fait récent, pas une prévision,
et l'IA n'en est pas la seule cause.</p>
{etudes_html()}
<h2>Dans « Mes vœux »</h2>
<p>Chaque vœu montre côte à côte sa zone pour votre profil et son niveau de robustesse. Les deux ne sont jamais réunis en une
seule note : l'une parle de l'admission, l'autre des métiers d'après.</p>
<h2>Dans la recherche</h2>
<p>La recherche de formations propose deux filtres : les cinq niveaux de robustesse, et le repère dans la filière. Ce sont des
filtres : la liste n'est jamais triée par la robustesse.</p>
<h2>À côté de l'insertion publiée</h2>
<p>Pour un BTS ou un BUT, la page de la formation montre aussi l'insertion publiée par le ministère, dans un encadré à part. Ces
chiffres n'entrent pas dans le score : ils décrivent des promotions passées, quelques mois après le diplôme.</p>
<h2>Les versions du modèle</h2>
<ul>
{versions}
</ul>
<p class="muted small">Version actuelle : {esc(RJ.MODEL_VERSION)} pour les métiers, {esc(RF.MODEL_VERSION)} pour les formations.
Les sources et leurs années sont données sur chaque page, sous « D'où vient ce chiffre ? ». Pour en parler à quelqu'un, voyez
<a href="/#/info/aide">Se faire aider</a>.</p>"""
