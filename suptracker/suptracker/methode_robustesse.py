"""Owner, 2026-11-17: « Comment on calcule la robustesse 2035 », the method page of the robustesse indicator (robustesse.py for the
jobs, robustesse_formation.py for the formations) and the CHANGELOG of the model versions. One source for the page and the app,
served like the trust pages (legal.py): `/robustesse` (indexable, readable without JavaScript) and `/api/page/robustesse`
(`#/info/robustesse`).

Rules (scripts/redteam_methode.py, redteam_langage.py, redteam_conformite.py): vouvoiement, short sentences, never a chance or a
promise, the weights and thresholds READ from the modules' constants (never typed twice), every model version of the modules in
the changelog, every string escaped.
"""
from __future__ import annotations

import re
import html
import json
from pathlib import Path

from . import insertion as INS
from . import robustesse as RJ
from . import robustesse_diagnostics as RD
from . import robustesse_indices as RI
from . import robustesse_facteur as RFA
from . import robustesse_regle38 as R38
from . import robustesse_socle as R11
from . import robustesse_echelle as R12
from . import robustesse_echelle13 as R13
from . import robustesse_echelle14 as R14
from . import robustesse_emprunts as R4
from . import robustesse_formation as RF
from . import robustesse_message as RM
from . import robustesse_t1 as T1
from . import robustesse_t4 as T4
from . import robustesse_v16 as V16
from . import robustesse_v8 as V8
from . import robustesse_barriere as RBA
from . import robustesse_demande_offre as DO
from . import robustesse_concours as RCO
from . import robustesse_projection_gel as PJ

# every version of the model, newest first: (version, date, what changed). The modules' MODEL_VERSION must be listed.
CHANGELOG = (
    ("2027.13-f", "27 décembre 2026",
     "Une formation ne se lit plus en cinq niveaux. Elle reçoit un message : « Signaux plutôt favorables pour ses métiers » ou "
     "« Métiers à regarder de près ». Ce message n'est donné que si la place de la formation tient dans au moins 8 tirages de "
     "poids sur 10 et dans chacune des six autres lectures des sources. Les deux questions doivent aussi être du bon côté. Sinon, la page dit qu'il n'y a pas de tendance nette, ou pas de "
     "tendance calculée. La variété des métiers ne compte plus dans cette lecture. Le score des métiers et leurs cinq niveaux ne "
     "changent pas (pré-enregistrements 62 et 63)."),
    ("2027.12-f", "17 décembre 2026",
     "Un cycle préparatoire scientifique de l'université (CUPGE) sans niveau prend celui de la classe préparatoire de sa discipline : "
     "MP2I pour l'informatique, BCPST pour les sciences de la vie, PCSI pour la chimie, PTSI pour les sciences de l'ingénieur, MPSI sinon. "
     "Une préparation au professorat sans niveau prend celui du métier de professeur des écoles, après un master et un concours. "
     "Dans les deux cas, la confiance de la formation d'appui est gardée et dite « réduite » (pré-enregistrement 59)."),
    ("2027.11-f", "9 décembre 2026",
     "Le bachelor d'une école d'ingénieurs prend le niveau du cycle ingénieur de la même école, à la même adresse. Ce niveau "
     "vaut si l'élève y poursuit : le passage n'est pas automatique. C'est le niveau du cycle ingénieur, pas celui de la spécialité "
     "du bachelor, et la confiance est dite « réduite ». Sans cycle ingénieur de l'école sur Parcoursup, le bachelor reste sans niveau. "
     "Certains diplômes nationaux n'ont pas de fiche Onisep : BTS, BPJEPS, DEJEPS, DEUST, certificats de spécialisation, DSP, "
     "diplômes d'État. Ils sont lus par la fiche RNCP du même type et du même intitulé, comme les titres professionnels. Une fiche qui n'est plus "
     "active est remplacée par celle que France Compétences désigne. Ce lien reste dit « moins sûr »."),
    ("2027.4 / 2027.10-f", "9 décembre 2026",
     "Le Cedefop et « Les métiers en 2030 » se contredisent parfois sur l'emploi de demain d'un métier. L'emploi réellement "
     "observé par la Dares sur les dix dernières années départage alors les deux sources. On garde celle "
     "qui va dans le même sens, on écarte l'autre, et la confiance est dite « réduite ». Cela ne concerne que ces métiers. "
     "Quand l'emploi observé ne départage pas nettement les deux sources, le métier reste sans niveau. Les formations qui mènent "
     "à ces métiers en tiennent compte. Par ailleurs, 59 métiers dont la fiche Onisep ne donne pas de code ROME sont reliés par leur "
     "nom au répertoire de France Travail. Chaque lien a été vérifié à la main ; il reste dit « moins sûr »."),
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
         "Limites : peu de professions, un seul mois comparé, des embauches et non l'emploi. Un lien ne prouve pas une cause.",
         AUTRE_DATE]
    return "<h3>Notre vérification avec les embauches</h3>\n" + "\n".join(f"<p>{x}</p>" for x in p)


# owner, 2026-12-09: the jobs whose two demand sources disagree, arbitrated by the employment the Dares observed; the counts and
# the years are read from what the build stored (r35_validation « arbitrage_dares »), never typed
def arbitrage_html() -> str:
    a = RJ.validation(cle="arbitrage_dares")
    if not a or not a.get("annees_debut"):
        return ""
    d, f = a["annees_debut"], a["annees_fin"]
    reste = a["desaccord"] - a["notes"]
    return f"""<h2>Quand les deux sources sur l'emploi de demain se contredisent</h2>
<p>Pour {nb(a["desaccord"])} métiers, le Cedefop et « Les métiers en 2030 » disent l'inverse. Nous regardons alors l'emploi
réellement observé par la Dares dans les familles professionnelles du métier : la moyenne de {d[0]} à {d[-1]}, comparée à
celle de {f[0]} à {f[-1]}. On compare la place du métier parmi les autres dans chaque classement. On garde la source dont le
classement est le plus proche de l'emploi observé, avec un écart d'au moins {fr(a["marge"] * 100, 0)} points sur 100 ; l'autre
source est écartée. La confiance du métier est alors dite « réduite ».</p>
<p>Le départage a joué pour {nb(a["arbitres"])} métiers : {nb(a["cedefop"])} gardent le Cedefop, {nb(a["m2030"])}
« Les métiers en 2030 ». {nb(a["notes"])} ont désormais un niveau. {nb(reste)} restent sans niveau : pas de chiffres de la
Dares pour leurs familles, un départage trop serré, ou un autre manque de données. L'emploi passé ne prédit pas l'emploi futur.
Il sert seulement à départager, jamais à noter un autre métier.</p>"""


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


def fr(x: float, d: int = 2) -> str:
    """A decimal in French (comma, true minus), trailing zeros kept to `d` digits."""
    return f"{x:.{d}f}".replace(".", ",").replace("-", "\u2212")


def pct(x: float) -> str:
    return f"{round(100 * x):d} %".replace("-", "\u2212")


def nb(n: int) -> str:
    """A count in French: thousands separated by a narrow no-break space."""
    return f"{int(n):,}".replace(",", "\u202f")


# owner, 2026-12-06 (remodel phase 1): the exact formula, read from the modules' constants, never typed twice
def formule_html() -> str:
    lo = {k: (pct(a), pct(b)) for k, (a, b) in RJ.BOUNDS.items()}
    w = RJ.W_IA + RJ.W_DEM
    wn = RF.W_JOBS + RF.W_DIV
    return f"""<details class="more-card"><summary>La formule exacte, terme par terme</summary>
<p>Pour un métier :</p>
<ul>
<li>IA = 100 × (1 − exposition × (1 − part d'aide)). L'exposition est celle de l'OIT, entre 0 et 1. La part d'aide est la part
des usages où l'IA aide le travail au lieu de le faire.</li>
<li>Chaque source de demande est ramenée entre 0 et 100, entre deux bornes fixes. Cedefop : de {lo["ced"][0]} à {lo["ced"][1]}
de postes à pourvoir. « Les métiers en 2030 » : de {lo["m2030"][0]} à {lo["m2030"][1]}. Recrutements difficiles : de
{lo["bmo"][0]} à {lo["bmo"][1]}.</li>
<li>Demande = ({fr(RJ.W_CED, 1)} Cedefop + {fr(RJ.W_M2030, 1)} Métiers 2030 + {fr(RJ.W_BMO, 1)} recrutements difficiles), divisé
par la somme des poids des sources présentes. Quand le Cedefop et « Les métiers en 2030 » se contredisent, l'emploi observé par
la Dares garde l'une des deux et écarte l'autre (voir plus bas).</li>
<li>Score du métier = ({fr(RJ.W_IA)} IA + {fr(RJ.W_DEM)} demande) / {fr(w)}.</li>
<li>Scénario « IA accélérée » : l'exposition est multipliée par le rapport du scénario de l'OCDE, à défaut par
{fr(RJ.S1_EXP)}, sans dépasser 1. La part d'aide est multipliée par {fr(RJ.S1_AUG, 1)}.</li>
<li>Scénario « transition bas-carbone » : « Les métiers en 2030 » est lu dans sa variante bas-carbone officielle.</li>
</ul>
<p>Pour une formation :</p>
<ul>
<li>Métiers = moyenne des scores de ses métiers notés, pesés par leur part dans ses débouchés.</li>
<li>Diversité = 100 × entropie des débouchés entre les 10 grands groupes de métiers, divisée par ln 10.</li>
<li>Score dans la filière = ({fr(RF.W_JOBS)} métiers + {fr(RF.W_INS)} insertion + {fr(RF.W_DIV)} diversité +
{fr(RF.W_COMP)} compétences), divisé par la somme des poids des éléments présents.</li>
<li>Score du niveau affiché = ({fr(RF.W_JOBS)} métiers + {fr(RF.W_DIV)} diversité) / {fr(wn)}. Le niveau ne lit donc ni
l'insertion ni les compétences.</li>
</ul></details>"""


# every perturbation of the stability test, in words (red team DG: a stored perturbation without a label fails)
PERT = {
    "poids": "Tous les poids tirés au hasard",
    "poids_metier": "Poids de l'IA et de la demande",
    "poids_demande": "Poids des trois sources de demande",
    "poids_formation": "Poids des métiers et de la diversité",
    "sans_cedefop": "Sans le Cedefop",
    "sans_metiers_2030": "Sans « Les métiers en 2030 »",
    "sans_bmo": "Sans les recrutements difficiles",
    "sans_aei": "Sans la part d'aide de l'IA",
    "sans_arbitrage": "Sans départager le Cedefop et « Les métiers en 2030 »",
    "exposition_ocde": "Exposition de l'OCDE à la place de l'OIT",
    "exposition_lift": "Exposition du LIFT à la place de l'OIT",
    "min_max": "Autre échelle : du plus bas au plus haut",
    "centre_reduit": "Autre échelle : écarts à la moyenne",
    "rangs": "Autre échelle : les rangs",
    "correspondances": "Un seul code métier international par métier",
}
TERMES = {"ia": "Résistance à l'IA", "cedefop": "Cedefop", "m2030": "Les métiers en 2030", "bmo": "Recrutements difficiles",
          "metiers": "Métiers visés", "diversite": "Diversité des débouchés"}
# the pre-registration of the remodel (docs/robustesse/): version, date, file, SHA-256 of the file as committed (red team DG
# checks it), what the version is about. A version is only ever ADDED (owner, 2026-12-06: v1 = public data only, no CASD).
PREENREGISTREMENT = (("0", "6 décembre 2026", "docs/robustesse/preenregistrement-v0.md",
                      "c1d5080b7883622557086106104c8a870f8a5d67192d00ff76d828a01955ea1c", "les tests et les règles de départ"),
                     ("1", "6 décembre 2026", "docs/robustesse/preenregistrement-v1.md",
                      "90a3baa7d363da935bf80ae0e3afdb11d5f4c2b84b30f294c580fc6b0a6db8bf",
                      "la refonte avec des données publiques uniquement"),
                     ("2", "7 décembre 2026", "docs/robustesse/preenregistrement-v2.md",
                      "9d5733ed542993ca12c71247c06a79e8d5b5c9b75d2e3c284d5e32525751b93c",
                      "les six décisions du propriétaire et les règles du nouveau calcul, en ombre"),
                     ("3", "7 décembre 2026", "docs/robustesse/preenregistrement-v3.md",
                      "0f7aeb74d20626ae86c1b63cfaa3ed1a142cb414e4f0797615e210812c3ddf37",
                      "retour au cahier des charges : T1-p corrigé, classement 3.8 avec veto, classe probabilisée, facteur latent"),
                     ("4", "7 décembre 2026", "docs/robustesse/preenregistrement-v4.md",
                      "a8c33df1093f48c86a57b29e1723555d0ae940e250d8e3ab062eeaa1f33b618e",
                      "classer les formations sans chiffre propre : écoles, emprunt des BTS, lecture par les métiers"),
                     ("5", "8 décembre 2026", "docs/robustesse/preenregistrement-v5.md",
                      "daa3841cc469046e523208645be0244ad1d7f5789df56a89ebd212a38c098325",
                      "le module de demande du backtest T1-p, gelé avant l'effet minimal détectable"),
                     ("6", "9 décembre 2026", "docs/robustesse/preenregistrement-v6.md",
                      "71b02cf3d538dc492de17e4b6ffde527de05feaf660bba85d287f8419986b4d3",
                      "les poids du classement 3.8 sans salaire publié, et un test de stabilité refait sur de nouvelles données"),
                     ("7", "9 décembre 2026", "docs/robustesse/preenregistrement-v7.md",
                      "847e9ff91f1919bd3baaad3b17decc388cfec4dd653986c262611ab6568e13e2",
                      "le modèle commun d'exposition à l'IA, précisé avant son calcul"),
                     ("8", "10 décembre 2026", "docs/robustesse/preenregistrement-v8.md",
                      "2b5eb34c09e1787851d6cfd1ffd37c542c1b51fa98d2ac4d050e65519284f4d6",
                      "passerelles entre métiers, afflux de diplômés, simulations par groupes et test sur le passé à l'origine 2012"),
                     ("9", "10 décembre 2026", "docs/robustesse/preenregistrement-v9.md",
                      "365fe26a82665037d38c5448bd256d4ea7154dda556e0909cd6fb765cbd4e4f4",
                      "l'empreinte de « Les métiers en 2020 », la source du test sur le passé à l'origine 2012"),
                     ("10", "10 décembre 2026", "docs/robustesse/preenregistrement-v10.md",
                      "cfe30c05fcbf3b0fa0a5ac42deb5db5e807185b1780564f753b95106e8cdae3d",
                      "le module de demande avec les BMO 2016 à 2026 : origines glissantes 2016 à 2020, prévisions gelées en 2024"),
                     ("11", "10 décembre 2026", "docs/robustesse/preenregistrement-v11.md",
                      "5c12ecae00febc361c66d769d2db9337a02b80ba1881f378f2375be6ac5981f2",
                      "cahier des charges révision 109, étape 1 : le socle et le rapport de couverture"),
                     ("12", "10 décembre 2026", "docs/robustesse/preenregistrement-v12.md",
                      "60a5e222267885469b2dc84173394e0769d4cdaefbd4a7ab57a71170ecc8f209",
                      "un chiffre pour chaque formation (échelle A, B, C, D), avec son niveau de confiance"),
                     ("13", "10 décembre 2026", "docs/robustesse/preenregistrement-v13.md",
                      "d1c59bef29d8bd638401c67e0541e0d814b162f830b4797b92c4cbb78711cdcf",
                      "l'échelle jusqu'à toutes les formations, choisie après la version 12 (exploratoire)"),
                     ("14", "11 décembre 2026", "docs/robustesse/preenregistrement-v14.md",
                      "f1f565f8cc79570d56c897f5003871552c8b617620f9eac071a9293ebb4c9c01",
                      "les prépas et le BPJEPS par des chiffres publiés enchaînés (exploratoire)"),
                     ("15", "11 décembre 2026", "docs/robustesse/preenregistrement-v15.md",
                      "f41fbe388946a4a6b30497e2061d631584d23a4f21b7013ca69f23629088d492",
                      "le modèle d'insertion à court terme et le test T4 (rétrospectif exploratoire, prévisions 2025 gelées)"),
                     ("16", "11 décembre 2026", "docs/robustesse/preenregistrement-v16.md",
                      "a44757805846eb10b7e1cff8985e58897df947c3409337946fab99bc543cc7e0",
                      "échelle commune, formules corrigées, lois a priori, classement version 1 de toutes les formations, porte et retrait"),
                     ("17", "11 décembre 2026", "docs/robustesse/preenregistrement-v17.md",
                      "6daf234ba2a93d874198e613187190ec6f1b5b4c19a98256c2bfcb28b9f0c05c",
                      "la clé des cellules InserSup avec l'UAI et les précisions de calcul de la version 16, avant tout calcul"),
                     ("18", "11 décembre 2026", "docs/robustesse/preenregistrement-v18.md",
                      "2eb6ced8c58c7b97bd47efa9c13a48781a26f4490d5a34e441277c6cba746865",
                      "le salaire à 12 et 18 mois lu sur les promotions 2020 à 2022 (choix du propriétaire) et le centre du niveau D"),
                     ("19", "11 décembre 2026", "docs/robustesse/preenregistrement-v19.md",
                      "9834f184630d6d888db7a658c7ccf34172b724ba30ae90933bd77e223ca4547b",
                      "trois corrections de la chaîne rm16 trouvées en relecture : chaque promotion dans les profils, la loi du BTS en apprentissage, l'empreinte des entrées"),
                     ("20", "11 décembre 2026", "docs/robustesse/preenregistrement-v20.md",
                      "6e4f93a571447c180b2cb8144e9208cad3063c9970b435a1902f2b17d9ceba61",
                      "la composition des admis dans le modèle du test T4 : prévisions de la promotion 2025 gelées une seconde fois"),
                     ("21", "11 décembre 2026", "docs/robustesse/preenregistrement-v21.md",
                      "ed7a8317d74956046ac9049061dd7e8a7f1a431da2fc47ac7d08eab5d5f8c868",
                      "la promotion lue pour la composition et le salaire des classes (trois corrections trouvées en relecture)"),
                     ("22", "11 décembre 2026", "docs/robustesse/preenregistrement-v22.md",
                      "ff9663b8c4cefc9abf8a6087704bf3a99e385b07af3c18ad9563d086049b953e",
                      "le niveau C de l'échelle de confiance, dernier recours de la chaîne rm16 : toutes les formations classées"),
                     ("23", "11 décembre 2026", "docs/robustesse/preenregistrement-v23.md",
                      "4100f33b85e9f42fc299debb05fe1a397323bf3c22a4f04baf4f7cc4f336c008",
                      "l'horizon lu pour un BTS extrapolé et pour les lois de remplacement du test T3 (deux corrections trouvées en relecture)"),
                     ("24", "11 décembre 2026", "docs/robustesse/preenregistrement-v24.md",
                      "cc86bf2ecc355d95e9a4bd9111ae693ef75d87ce948fcf2d587421b81685c9bc",
                      "le salaire de l'alternative à 24 mois du test T3 : son propre statut, jamais celui de 30 mois"),
                     ("25", "11 décembre 2026", "docs/robustesse/preenregistrement-v25.md",
                      "745f851c6ad90f841276ed3adc0e590d8eab4c610da2ad237d32fa468475468d",
                      "le poids de secours des masters d'une licence, lu à la promotion classée"),
                     ("26", "12 décembre 2026", "docs/robustesse/preenregistrement-v26.md",
                      "894a045fee7f7a60959374bc786b83ae84deb5c92639a5a8714543471b7f0753",
                      "une meilleure loi de remplacement du salaire et deux classements côte à côte, A et B"),
                     ("27", "14 décembre 2026", "docs/robustesse/preenregistrement-v27.md",
                      "04839dec78274b0252406d840970596bfb18ca89c5c3b980531141094edf185c",
                      "la demande et l'offre (modules 3.3 et 3.4) : les sept points ouverts du cahier des charges"),
                     ("28", "14 décembre 2026", "docs/robustesse/preenregistrement-v28.md",
                      "4579394feb9dd95abb2c9a534c79b641840190b1aace899403907d519f40f539",
                      "les passages entre nomenclatures et les sources des modules 3.3 et 3.4"),
                     ("29", "14 décembre 2026", "docs/robustesse/preenregistrement-v29.md",
                      "db2806ba5aead25090d762802af9781101eb2cb994085ec694c7080472159bd3",
                      "les précisions de calcul des modules 3.3 et 3.4"),
                     ("30", "14 décembre 2026", "docs/robustesse/preenregistrement-v30.md",
                      "57583bc30f80eae11db75d5f353c5651d04835abd187afa2c0238d550abd9fa5",
                      "une erreur d'unité dans le critère du stock (modules 3.3 et 3.4)"),
                     ("31", "14 décembre 2026", "docs/robustesse/preenregistrement-v31.md",
                      "954bce281e1f9adc548b27b8c100e2d256d38403da1dcce28e93d9190c23c6dc",
                      "deux erreurs de code des modules 3.3 et 3.4 (υ et π)"),
                     ("32", "14 décembre 2026", "docs/robustesse/preenregistrement-v32.md",
                      "2fff0efc0ea966889eed702d2d0cda7cfad9e32579b504429658708f0b311905",
                      "la poursuite d'études des écoles (modules 3.3 et 3.4)"),
                     ("33", "14 décembre 2026", "docs/robustesse/preenregistrement-v33.md",
                      "9310b3e45059bea755c5d2931e7348e0866d13d26c90f5a9f7e0828922565c7c",
                      "l'intitulé d'un master lu sur sa dernière session (modules 3.3 et 3.4)"),
                     ("34", "14 décembre 2026", "docs/robustesse/preenregistrement-v34.md",
                      "001ae7501996fe834755694b22481cff1a61a9a5af9e59d456f128ceec398352",
                      "une capacité publiée à zéro reste zéro (modules 3.3 et 3.4)"),
                     ("35", "14 décembre 2026", "docs/robustesse/preenregistrement-v35.md",
                      "6340d1799b58b57d49e0c160dc91cb26bdc744aa5d88a60c1819abff42c242b9",
                      "un nombre de candidats publié à zéro reste zéro (modules 3.3 et 3.4)"),
                     ("36", "14 décembre 2026", "docs/robustesse/preenregistrement-v36.md",
                      "3c39ae35ee423abc74d08aaf4410fe86ea1f0673c9549c424bcc7d541671526d",
                      "une ligne Inserjeunes masquée compte dans le rattachement unique d'un BTS (modules 3.3 et 3.4)"),
                     ("37", "14 décembre 2026", "docs/robustesse/preenregistrement-v37.md",
                      "c0df8220256d09047eb13ec224a4816f5f04bed9eb6fd770f46c64aa710114ee",
                      "le décompte des BTS par source de leur taux de poursuite peut bouger (modules 3.3 et 3.4)"),
                     ("38", "14 décembre 2026", "docs/robustesse/preenregistrement-v38.md",
                      "7215c7d4e5515f6fc9c2f23a74f93f2d1f53031865ca7b689134df4a9b973bbd",
                      "le stock reçoit tous les postes à pourvoir, pas seulement les débutants (module 3.4)"),
                     ("39", "14 décembre 2026", "docs/robustesse/preenregistrement-v39.md",
                      "ae7e25a1ecc6a106042b15cf181a610a1893ed1319bb945690ec4b9458935521",
                      "la version 38 complétée des nombres gelés de la version 0 qu'elle omettait (module 3.4)"),
                     ("40", "14 décembre 2026", "docs/robustesse/preenregistrement-v40.md",
                      "6cda3d1cbe3105c9bf23f2711ac3b1dcce3ec9b060a7cb2e1515dde8e9cca4de",
                      "le niveau de tension de chaque famille, lu dans l'API de France Travail (module 3.4)"),
                     ("41", "14 décembre 2026", "docs/robustesse/preenregistrement-v41.md",
                      "aed452db793267ce15c6d534624350e09c0bea2423880b26b463a942f692200f",
                      "un niveau de tension pour les familles que personne ne mesure : la médiane, confiance faible (module 3.4)"),
                     ("42", "15 décembre 2026", "docs/robustesse/preenregistrement-v42.md",
                      "eb75e465029260017ca25f2fed015df737d9ab42d9d17183add97dbb6e673a2b",
                      "la tension des familles de la fonction publique, lue dans les concours de la DGAFP (module 3.4)"),
                     ("43", "15 décembre 2026", "docs/robustesse/preenregistrement-v43.md",
                      "95057ca449cee7fa48fadc9f91499ac3903dcfc18e6526c1722a9d62316484da",
                      "le critère du stock lu sur l'emploi lissé sur trois ans (module 3.4)"),
                     ("44", "15 décembre 2026", "docs/robustesse/preenregistrement-v44.md",
                      "732c04b18980e6b14aa6291154b6a315325380656d38cf6caa41fc4105b51f2c",
                      "le critère du stock nourri par « Les métiers en 2022 », la prévision de la période testée (module 3.4)"),
                     ("45", "15 décembre 2026", "docs/robustesse/preenregistrement-v45.md",
                      "245961941388b8bbb52a3c633801fcbb7f08be373e74703b32fdc849e0f48ba6",
                      "le stock jugé contre deux méthodes simples et sur sa dérive, la part de l'emploi publiée à côté (module 3.4)"),
                     ("46", "15 décembre 2026", "docs/robustesse/preenregistrement-v46.md",
                      "ac0ad3ea8e1e37d551a900a650c882df471434a41bc973dd9b6e64f280124865",
                      "le test de stabilité jugé sur la lecture affichée, un stock qui combine les flux et la tendance"),
                     ("47", "15 décembre 2026", "docs/robustesse/preenregistrement-v47.md",
                      "ce1df34fc08c370ea56b26f57078a0e4af18b55da511e3a2405e3c1983abba8d",
                      "un pont vers les familles de métiers ancré sur l'emploi publié de chaque famille"),
                     ("48", "15 décembre 2026", "docs/robustesse/preenregistrement-v48.md",
                      "317551310200b30267c367b88915e295540173927df3a33a7a3a8a67e3cc2416",
                      "la stabilité du chiffre d'emploi affiché sur la fiche formation"),
                     ("49", "15 décembre 2026", "docs/robustesse/preenregistrement-v49.md",
                      "eb9acd76edb10d94b4d851af4bf8e091ca695230ae1fc06575bc26e9ace241a6",
                      "l'estimation d'une licence sur ses seuls sortants"),
                     ("50", "15 décembre 2026", "docs/robustesse/preenregistrement-v50.md",
                      "52a7852d6ddf84530869ccf89205e1e8cd0874ab1af9907ade4eb32ed2381925",
                      "tout juger avec les données publiques d'aujourd'hui : une porte ouverte et un indice de confiance"),
                     ("51", "16 décembre 2026", "docs/robustesse/preenregistrement-v51.md",
                      "9c5c59c2fb00f74ec7e41885a4ba9eed6a614d67c20879d1a0c866ba52d9e437",
                      "la projection 2035 des familles de métiers et des formations, et les entrées du stock corrigées"),
                     ("52", "16 décembre 2026", "docs/robustesse/preenregistrement-v52.md",
                      "2e4198ae0aeddc71527cfe3f692e667104f6ad718c013b403b0d02956e86beb0",
                      "les masters absents de la dernière session MonMaster : zéro candidat après leur dernière session"),
                     ("53", "16 décembre 2026", "docs/robustesse/preenregistrement-v53.md",
                      "3ba9eb96c53d83597bbacf35531568e02be05260a0ef466d1d6057ed552f0f6c",
                      "la liste complétée des champs que la correction des masters peut changer"),
                     ("54", "16 décembre 2026", "docs/robustesse/preenregistrement-v54.md",
                      "b19049af495cd067ae687d1d3f2c94e811e03eabee28c49e8c9368609760ad8b",
                      "les liens entre formations et métiers validés par le propriétaire, et la projection refaite une fois avec eux"),
                     ("55", "16 décembre 2026", "docs/robustesse/preenregistrement-v55.md",
                      "96d4a667540f139d31356d1c48a91a4942661003c6337b8ecfa97ab0e4c5d2bc",
                      "le type de diplôme dans les résultats par formation (relecture de Codex), et la projection refaite une fois"),
                     ("56", "16 décembre 2026", "docs/robustesse/preenregistrement-v56.md",
                      "7b63fdabc9908dfd7dab6d915dc9c7c14541727c0f2ef4d1d0c918ea34996a11",
                      "les liens repris par le propriétaire (règle de niveau, formations sans double compte), et la projection refaite une fois"),
                     ("57", "17 décembre 2026", "docs/robustesse/preenregistrement-v57.md",
                      "3daae2eab7a91163414186c96a3b63d1158f7fa57117c80f3568087607257bcb",
                      "la perspective empruntée des 60 formations sans sortie (formation ou famille d'arrivée), et deux règles d'emprunt du site"),
                     ("58", "17 décembre 2026", "docs/robustesse/preenregistrement-v58.md",
                      "842d1e4c170987ca7047e370942f8279c48ae15db8f3e8b7867e33a005f4431e",
                      "une formation d'arrivée reliée sans sortants à elle (la licence 35543 du CUPGE de Vannes)"),
                     ("59", "17 décembre 2026", "docs/robustesse/preenregistrement-v59.md",
                      "2d3f3d4ee5c5c11ca628323689d6eb24ec6b2e64f6297e1445984fc6810041c2",
                      "le niveau du site des CUPGE (la prépa de leur discipline) et des préparations au professorat (le métier de professeur des écoles)"),
                     ("60", "17 décembre 2026", "docs/robustesse/preenregistrement-v60.md",
                      "0575059247c8a9b4e982fab01695af9b18d72c2cec35d4d814eba87885d1472e",
                      "le fichier InserSup republié par le ministère : la liste exacte de ses 139 colonnes"),
                     ("61", "18 décembre 2026", "docs/robustesse/preenregistrement-v61.md",
                      "f05a5797822b8cc7c201984367a9a5bf468efcdb3239be92d30d359f823626ff",
                      "plus de salaire tiré au hasard ; les bachelors des écoles de commerce lus aussi « sous condition de poursuite "
                      "d'études »"),
                     ("62", "27 décembre 2026", "docs/robustesse/preenregistrement-v62.md",
                      "bbddfb86dacc6d33938490eac0f3c7b9b6da241b1cf27f5cac0ee339aa7b0df2",
                      "trois messages à la place des cinq niveaux des formations, et les deux tests qui les jugeront"),
                     ("63", "28 décembre 2026", "docs/robustesse/preenregistrement-v63.md",
                      "6ed2bf0479f81055b60f0b0cab41208035385bf57c12809dc7ef098d0fb793a7",
                      "quatre corrections à la version 62, sans changer sa règle"))

# SHA-256 of docs/robustesse/messages-v62.json (robustesse_message.GEL): today's clear messages, frozen for tests A and B of v62
EMPREINTE_MESSAGES: str | None = "94d009f5fccd1d27bcbf4f99be36928030ec18ed73efc86290ce0f7fac544683"
# pre-registration v62: the four answers a formation can get, in the words of its card (one wording for the page and the app)
MESSAGE_TITRES = {"favorable": "Signaux plutôt favorables pour ses métiers", "regarder": "Métiers à regarder de près",
                  "pas_net": "Pas de tendance nette : regardez métier par métier", "non_calcule": "Pas de tendance calculée pour cette formation"}
LECTURE_NOMS = {"exposition_lift": "l'indice du LIFT à la place de l'exposition de l'OIT", "sans_cedefop": "sans le Cedefop",
                "sans_metiers_2030": "sans « Les métiers en 2030 »", "sans_bmo": "sans l'enquête sur les recrutements",
                "sans_aei": "sans la part d'aide de l'IA", "sans_arbitrage": "avec les deux sources de postes, même quand la Dares les a départagées"}


def _messages_mesures() -> dict:
    """The stored measures of the messages (robustesse_message.mesures); {} before the first build that computed them."""
    return (RD.stored() or {}).get("messages") or {}


def _ordered(d: dict | None) -> list:
    """A block's terms in TERMES order (the stored JSON is key-sorted)."""
    d = d or {}
    return [(k, d[k]) for k in TERMES if k in d]


def _poids_html(d3: dict) -> str:
    rows = "".join(f'<tr><td data-label="Élément">{esc(TERMES[k])}</td><td data-label="Poids prévu">{pct(v["nominal"])}</td>'
                   f'<td data-label="Part réelle des écarts">{pct(v["part_variance"])}</td></tr>'
                   for blk in ("metiers", "formations_niveau") for k, v in _ordered(d3.get(blk)))
    return (f'<table class="stack"><thead><tr class="stack-head"><th scope="col">Élément</th><th scope="col">Poids prévu</th>'
            f'<th scope="col">Part réelle des écarts</th></tr></thead><tbody>{rows}</tbody></table>')


def diagnostics_html() -> str:
    """Remodel phase 1 (owner, 2026-12-06): the diagnostics 1.8 and the stability test of the CURRENT model, measured at build
    (robustesse_diagnostics); every figure read, every sentence follows the figures and the module's thresholds."""
    pre = "".join(f"<li>Version {esc(v)}, déposée le {esc(d)} : {esc(o)}. Empreinte SHA-256 : <code class='empreinte'>{esc(h)}</code>.</li>"
                  for v, d, _f, h, o in PREENREGISTREMENT)
    pre_html = f"""<h3>Avant de changer le calcul</h3>
<p>Ce que la nouvelle version devra prouver est fixé à l'avance, dans un document daté. Il est déposé dans le dépôt de code de
SupCompass. Son empreinte permet de vérifier qu'il n'a pas été modifié après coup.</p>
<ul>
{pre}
</ul>"""
    r = RD.stored()
    if not r:
        return f"<h2>Ce que nous avons vérifié sur ce calcul</h2>\n{pre_html}"
    g = r["diagnostics"]
    p = []
    d1 = g["d1"]["par_famille"]
    if d1.get("spearman") is not None:
        p.append(f"Le Cedefop et « Les métiers en 2030 » prévoient tous deux des postes à pourvoir. Leurs classements des "
                 f"{nb(d1['n'])} familles de métiers ont une corrélation de rangs de {fr(d1['spearman'])}, sur une échelle de "
                 f"\u22121 à 1.")
        p.append("Elles disent presque la même chose : les additionner compte deux fois la même information."
                 if d1["spearman"] > RD.ALERTES["d1"] else "Elles apportent bien deux informations différentes.")
    d2 = g["d2"]
    if d2.get("premiere_composante") is not None:
        p.append(f"Les trois sources de demande ne se résument pas à une seule mesure : la principale tendance commune "
                 f"explique {pct(d2['premiere_composante'])} de leurs écarts." if not d2["alerte"] else
                 f"Les trois sources de demande se résument presque à une seule mesure : la principale tendance commune "
                 f"explique {pct(d2['premiere_composante'])} de leurs écarts.")
    d3 = g["d3"]
    lourds = [(k, v) for blk in ("metiers", "formations_niveau") for k, v in _ordered(d3.get(blk))
              if v.get("part_variance") is not None and abs(v["part_variance"] - v["nominal"]) > RD.ALERTES["d3"]]
    for k, v in lourds:
        p.append(f"L'élément « {TERMES[k]} » devait compter pour {pct(v['nominal'])} des écarts entre scores. Il en explique "
                 f"en réalité {pct(v['part_variance'])}.")
    if not lourds:
        p.append("Chaque élément pèse à peu près le poids prévu dans les écarts entre scores.")
    p.append(f"L'insertion ({pct(RF.W_INS)}) et les compétences ({pct(RF.W_COMP)}) comptent dans le score de la filière, mais pas "
             "dans le niveau affiché.")
    d4 = g["d4"]
    if d4.get("spearman") is not None:
        p.append(f"La diversité des débouchés et les compétences transférables ont une corrélation de rangs de "
                 f"{fr(d4['spearman'])}. " + ("Elles mesurent presque la même chose." if d4["alerte"] else
                                               "Elles ne mesurent pas la même chose."))
    d5 = g["d5"]
    if d5.get("ecart_absolu_moyen") is not None and d5.get("classes"):
        p.append(f"Pour les {nb(d5['n'])} formations dont l'insertion est publiée, l'enlever change le score de "
                 f"{fr(d5['ecart_absolu_moyen'], 1)} point en moyenne, et au plus de {fr(d5['ecart_absolu_max'], 1)}.")
        p.append(f"La plus étroite des classes du milieu mesure {fr(d5['classes']['plus_etroite'], 1)} points. "
                 + ("L'absence d'insertion peut donc changer le niveau d'une formation." if d5["alerte"] else
                    "L'absence d'insertion change donc peu le score."))
    st = r.get("stabilite")
    stab = ""
    if st:
        per = st["perturbations"]
        miss = [k for k in per if k not in PERT]
        if miss:
            raise ValueError(f"perturbation without a label: {miss}")
        rows = "".join(f'<tr><td data-label="Ce qui change">{esc(PERT[k])}</td>'
                       f'<td data-label="Métiers au même niveau">{pct(per[k]["metiers"]["meme_classe"])}</td>'
                       f'<td data-label="Formations au même niveau">{pct(per[k]["formations"]["meme_classe"])}</td></tr>'
                       for k in PERT if k in per)
        tous = per.get("poids") or next(iter(per.values()))
        pire = min((k for k in PERT if k in per and k != "poids"), key=lambda k: per[k]["formations"]["meme_classe"])
        ok = st["reussi"]["metiers"] and st["reussi"]["formations"]
        crit = st["criteres"]
        verdict = ("Le calcul actuel passe ce test." if ok else
                   "Le calcul actuel ne passe pas ce test : ses niveaux bougent trop quand on change ses réglages.")
        stab = f"""<h3>Les niveaux tiennent-ils si l'on change les réglages ?</h3>
<p>Nous avons refait le calcul en changeant ses réglages : les poids tirés au hasard {nb(st['tirages'])} fois, une source retirée,
une autre mesure de l'IA, une autre échelle. À chaque fois, nous regardons si chaque métier et chaque formation garde son niveau.</p>
<p>Il faudrait qu'au moins {pct(crit['meme_classe_min'])} gardent leur niveau, et que {pct(crit['deux_classes_max'])} au plus
changent de deux niveaux. {verdict}</p>
<p>Avec tous les poids tirés au hasard, {pct(tous['formations']['meme_classe'])} des formations et
{pct(tous['metiers']['meme_classe'])} des métiers gardent leur niveau. Ce qui change le plus les niveaux des formations :
{esc(PERT[pire][0].lower() + PERT[pire][1:])} ({pct(per[pire]['formations']['meme_classe'])} gardent leur niveau).</p>
<p>Un test réussi ne prouverait pas que le calcul est juste : un classement qui ne bouge jamais le réussirait aussi.</p>
<details class="more-card"><summary>Le résultat de chaque changement</summary>
<table class="stack"><thead><tr class="stack-head"><th scope="col">Ce qui change</th><th scope="col">Métiers au même niveau</th>
<th scope="col">Formations au même niveau</th></tr></thead><tbody>{rows}</tbody></table></details>"""
    items = "\n".join(f"<p>{x}</p>" for x in p)
    return f"""<h2>Ce que nous avons vérifié sur ce calcul</h2>
<p>Nous préparons une nouvelle version de la robustesse. Avant, nous avons mesuré les défauts du calcul actuel. Ces mesures
ne changent rien à ce que lit un élève. Pour une formation, elles portent sur ses anciens cinq niveaux, remplacés en janvier
2027 par un message ; ils restent calculés pour ces contrôles.</p>
{items}
<details class="more-card"><summary>Le poids réel de chaque élément</summary>
<p>Pour chaque élément, la part des écarts entre scores qu'il explique vraiment, à côté du poids prévu.</p>
{_poids_html(d3)}</details>
{stab}
{pre_html}"""


_NOMBRES = {2: "deux", 3: "trois", 4: "quatre", 5: "cinq"}


# module 3.1 start (owner, 2026-12-06): five AI-exposure measures compared on ISCO-08, by ranks; sentences follow the figures
def indices_html() -> str:
    r = RI.stored()
    if not r or not (r.get("comparaison") or {}).get("paires"):
        return ""
    c = r["comparaison"]
    lab = RI.LABELS
    ok = [p for p in c["paires"] if p["spearman"] is not None]
    accord = [p for p in ok if p["spearman"] >= RI.ACCORD]
    contre = [p for p in ok if p["spearman"] < RI.DESACCORD]
    def nom(p):
        return f"{esc(lab[p['a']])} et {esc(lab[p['b']])}"
    phrases = []
    if accord:
        phrases.append("<p>Vont dans le même sens (corrélation de rang d'au moins " + fr(RI.ACCORD, 1) + ") :</p><ul>"
                       + "".join(f"<li>{nom(p)} : {fr(p['spearman'])}</li>" for p in accord) + "</ul>")
    if contre:
        phrases.append("<p>Se contredisent ou s'ignorent (moins de " + fr(RI.DESACCORD, 1) + ") :</p><ul>"
                       + "".join(f"<li>{nom(p)} : {fr(p['spearman'])}</li>" for p in contre) + "</ul>")
    if not accord and not contre:
        phrases.append("<p>Aucune paire ne va nettement dans le même sens, aucune ne se contredit nettement.</p>")
    rows = "".join(
        f'<tr><th scope="row" data-label="Mesures">{nom(p)}</th><td data-label="Corrélation de rang">{fr(p["spearman"]) if p["spearman"] is not None else "—"}</td>'
        f'<td data-label="Classés à plus de {round(100 * RI.ECART_RANG)} points">{pct(p["ecart_30"]) if p.get("ecart_30") is not None else "—"}</td>'
        f'<td data-label="Groupes comparés">{nb(p["n"])}</td></tr>' for p in c["paires"])
    cov = "".join(f"<li>{esc(lab[k])} : {pct(v['part'])}</li>" for k, v in c["couverture"].items() if v.get("part") is not None)
    # Codex, PR #175: the count and the names follow the measures actually read (a missing file drops its index)
    lues = [k for k in RI.INDICES if k in c["indices"]]
    manquent = [k for k in RI.INDICES if k not in c["indices"]]
    mot = _NOMBRES.get(len(lues), str(len(lues)))
    absent = (f"<p>Non lue, faute de fichier : {', '.join(esc(lab[k]) for k in manquent)}.</p>") if manquent else ""
    hum = (r.get("humain") or {}).get("spearman_gpt4_humain")
    hum_p = (f"<p>Chez Eloundou et ses coauteurs, les notes de GPT-4 et celles des annotateurs humains se suivent "
             f"(corrélation de rang {fr(hum)}).</p>") if hum is not None else ""
    return f"""<h3>{mot.capitalize()} mesures de l'exposition à l'IA, comparées</h3>
<p>Cinq équipes ont mesuré l'exposition des métiers à l'IA. Nous les avons placées sur la même nomenclature internationale des
métiers, par les tables de passage officielles. Le calcul actuel n'utilise que celle de l'OIT. Cette comparaison ne change aucun niveau.</p>
<p>{nb(c['perimetre'])} groupes de métiers sont ceux des fiches du site, dont {nb(c['commun'])} couverts par les {mot} mesures lues.
Part couverte par chacune :</p><ul>{cov}</ul>
{absent}
{"".join(phrases)}
{hum_p}
<details class="more-card"><summary>Chaque paire de mesures</summary>
<p>La corrélation de rang va de −1 (ordres inversés) à 1 (même ordre). La dernière colonne compte les groupes dont les deux
rangs, sur 100, sont à plus de {round(100 * RI.ECART_RANG)} points l'un de l'autre.</p>
<table class="stack"><thead><tr class="stack-head"><th scope="col">Mesures</th><th scope="col">Corrélation de rang</th>
<th scope="col">Classés à plus de {round(100 * RI.ECART_RANG)} points</th><th scope="col">Groupes comparés</th></tr></thead>
<tbody>{rows}</tbody></table>
<p class="muted small">L'indice de Felten et ses coauteurs est centré et réduit : seuls ses rangs sont lus. Sources : OIT (2025),
OCDE (2026), Eloundou et al. (2024, fichier des auteurs, licence MIT), Felten, Raj et Seamans (2021), LIFT (2026).</p></details>"""


# module 3.1 (pre-registration v7), SHADOW: the common exposure factor; every figure read from r35_facteur, sentences follow them
def facteur_html() -> str:
    r = RFA.stored()
    if r and r.get("a_refaire"):
        return ("<h3>Une exposition commune aux cinq mesures</h3>\n<p>Ce modèle est calculé une fois, à part : le calcul prend "
                "plusieurs heures. Le dernier calcul publié porte sur d'autres données que celles du site. Il est à refaire : aucun "
                "chiffre n'est donc affiché ici.</p>")
    if not r or r.get("absent") or not r.get("critere"):
        return ""
    lab = RI.LABELS
    lo, hi = RFA.ACCEPTE
    rows = "".join(
        f'<tr><th scope="row" data-label="Mesure">{esc(lab[q])}</th>'
        f'<td data-label="Poids mesuré">{fr(r["poids"][q]["charge"])}</td>'
        f'<td data-label="Intervalle à 90 %">{fr(r["poids"][q]["ic90"][0])} à {fr(r["poids"][q]["ic90"][1])}</td>'
        f'<td data-label="Retrouvée sans elle">{pct(r["critere"][q]["couverture"]) if r["critere"][q]["couverture"] is not None else "—"}'
        f' sur {nb(r["critere"][q]["groupes"])} groupes</td></tr>' for q in RFA.INDICES if q in r["poids"])
    sans = [q for q in RFA.INDICES if (r["poids"].get(q) or {}).get("sans_poids")]
    hors = [q for q in RFA.INDICES if r["critere"][q]["couverture"] is None or not lo <= r["critere"][q]["couverture"] <= hi]
    sans_p = (f"<p>Sans poids mesurable : {', '.join(esc(lab[q]) for q in sans)}. Son intervalle contient zéro.</p>" if sans else
              "<p>Chaque mesure a un poids mesurable : aucun intervalle ne contient zéro.</p>")
    neg = [q for q in RFA.INDICES if (r["poids"].get(q) or {}).get("ic90") and r["poids"][q]["ic90"][1] < 0]
    if neg:
        sans_p += (f"<p>Le poids de la mesure « {' », « '.join(esc(lab[q]) for q in neg)} » est négatif : elle va en sens inverse de "
                   "l'exposition commune. Elle classe plus haut les métiers que les autres classent plus bas.</p>")
    if r["accepte"]:
        verdict = (f"<p>Le modèle passe son critère : sans chacune des mesures, les autres la retrouvent pour {pct(lo)} à "
                   f"{pct(hi)} des groupes. Il reste calculé à côté : aucun niveau affiché ne change.</p>")
    else:
        verdict = (f"<p>Le modèle ne passe pas son critère. Il faudrait que chaque mesure soit retrouvée pour {pct(lo)} à "
                   f"{pct(hi)} des groupes. Ce n'est pas le cas pour : {', '.join(esc(lab[q]) for q in hors)}.</p>"
                   "<p>L'exposition reste donc celle de l'OIT seule, comme prévu par le pré-enregistrement.</p>")
    return f"""<h3>Une exposition commune aux cinq mesures</h3>
<p>Le cahier des charges demande une seule exposition à l'IA, tirée de plusieurs mesures. Nous supposons que chaque mesure suit
une même exposition cachée, plus ses propres erreurs. Les mesures notées par un modèle de langage partagent une erreur commune.</p>
<p>Ce modèle est calculé sur {nb(r['groupes'])} groupes de métiers, ceux qui ont au moins deux mesures. Son poids, pour chaque
mesure, dit à quel point elle suit l'exposition commune.</p>
{sans_p}
{verdict}
<details class="more-card"><summary>Le poids de chaque mesure et le test</summary>
<p>Le test retire une mesure à la fois. Il prédit sa valeur à partir des quatre autres, avec une marge qui devrait la contenir
huit fois sur dix. La dernière colonne donne la part des groupes où c'est le cas.</p>
<table class="stack"><thead><tr class="stack-head"><th scope="col">Mesure</th><th scope="col">Poids mesuré</th>
<th scope="col">Intervalle à 90 %</th><th scope="col">Retrouvée sans elle</th></tr></thead><tbody>{rows}</tbody></table>
<p class="muted small">Modèle à un facteur, maximum de vraisemblance, {nb(r['reechantillonnages'])} rééchantillonnages des groupes
(graine {r['graine']}). Règles fixées avant le calcul : pré-enregistrement 7.</p></details>"""


# rule 3.8 of the specification (pre-registration v3), SHADOW: every figure read from r38_ombre, sentences follow the figures
R38_MOTS = {"tres_robuste": "Très robuste", "robuste": "Robuste", "moyenne": "Dans la moyenne", "plus_exposee": "Plus exposée",
            "tres_exposee": "Très exposée", "entre": "Entre deux niveaux"}
R38_RAISONS = {
    "aucun_chiffre": "aucun chiffre d'insertion publié pour ce type de formation (classes préparatoires, PASS, autres formations)",
    "chiffres_nationaux": "seulement des chiffres nationaux (écoles d'ingénieurs et de commerce, IFSI, EFTS)",
    "inserjeunes_masque": "BTS dont l'insertion n'est pas publiée par Inserjeunes (trop peu d'élèves)",
    "non_rattachee": "formation qui n'est pas rattachée avec certitude à une université ou à un lycée publiés",
    "plusieurs_lignes": "BTS publié en plusieurs lignes la même année (par exemple sous deux codes de diplôme)",
    "sans_metiers": "aucun métier documenté",
    "cereq_absent": "chiffres du Céreq absents", "reussite_absente": "réussite en licence ou en BUT non publiée",
    "poursuite_absente": "poursuite d'études non publiée", "insersup_absent": "insertion non publiée",
    "national_absent": "chiffre national absent",
}
R38_ECARTS_COURT = dict(R38.ECARTS)


def regle38_html() -> str:
    r = R38.stored()
    if not r or r.get("absent") is not None or not r.get("avec_classe"):
        return ""
    unknown = [k for k in r["raisons"] if k not in R38_RAISONS] + [k for k in r["ecarts"] if k not in R38_ECARTS_COURT]
    if unknown:
        raise ValueError(f"rule 3.8: reason or gap without a sentence: {unknown}")
    n = r["avec_classe"]
    parts = "".join(f"<li>{esc(R38_MOTS[k])} : {pct(r['parts'][k])}</li>" for k in R38.CLASSES[::-1])
    raisons = "".join(f"<li>{esc(R38_RAISONS[k])} : {nb(v)}</li>" for k, v in sorted(r["raisons"].items(), key=lambda x: -x[1]))
    sens = r["sensibilite_affichage"]
    seuils = " ; ".join(f"{pct(v)} avec un seuil de {pct(float(k))}" for k, v in sorted(sens.items()))
    lg = r.get("sensibilite_largeur") or {}
    largeur = ""
    if lg.get("formations"):
        qui = ("toutes les formations classées en ont au moins un" if lg["nationales"] == lg["formations"] else
               f"c'est le cas pour {nb(lg['nationales'])} formations classées")
        largeur = (f"<p>Un chiffre national, faute de chiffre propre, est tiré à ± {fr(lg['largeur'], 0)} points autour de sa "
                   f"valeur : {qui}. Avec ± {fr(lg['largeur_sens'], 0)} "
                   f"points, {pct(lg['meme_nominale'])} des formations gardent leur niveau le plus probable"
                   + (f" ({pct(lg['meme_nominale_nationales'])} de celles qui ont un chiffre national)"
                      if lg.get("meme_nominale_nationales") is not None and lg["nationales"] < lg["formations"] else "")
                   + f". {pct(lg['deux_niveaux'])} changent de deux niveaux ou plus. Le niveau serait « entre » deux niveaux "
                   f"pour {pct(lg['entre'])} d'entre elles, contre {pct(lg['entre_nominal'])} avec ± {fr(lg['largeur'], 0)} "
                   f"points.</p>")
    corr = r["correlations"]
    noms = {"c1": "l'emploi stable", "c2": "le salaire", "c3": "l'éventail des métiers proches"}
    cphr = " ; ".join(f"{noms[k.split('_')[0]]} et {noms[k.split('_')[1]]} : {fr(v)}" for k, v in corr.items() if v is not None)
    fusion = ("Deux critères disent presque la même chose : le classement devrait les réunir." if r["fusion"] else
              f"Aucune paire ne dépasse {fr(R38.CORR_FUSION, 1)} : les trois critères restent séparés.")
    def t3_para(t3: dict, conf: bool) -> str:
        verdict = ("La nouvelle règle passe ce test." if t3["critere"] else
                   "La nouvelle règle ne passe pas ce test : trop de formations changent de niveau quand on change les poids.")
        mes = (f" Pour chaque tirage, le niveau le plus probable est lu sur {nb(t3['tirages_mesure'])} tirages des chiffres de la "
               f"formation, toujours les mêmes." if t3.get("tirages_mesure") else "")
        if conf:
            parts = [f"« {esc(a)} »" for a in t3.get("millesimes") or []]
            if t3.get("promos"):
                parts.append(f"la promotion {esc(max(t3['promos']))}")
            new = " et ".join(parts)
            tete = ("Test confirmatoire, celui que le pré-enregistrement 6 prévoyait : de nouveaux tirages, sur des données "
                    f"d'insertion parues après lui{' (' + new + ')' if new else ''}.")
        else:
            tete = ("Test exploratoire : les poids ont été corrigés après avoir vu un premier résultat, sur ces mêmes données."
                    if not r.get("t3_confirmatoire") else
                    "Test exploratoire, gardé tel qu'il a été mesuré sur les données du dépôt : les poids avaient été corrigés "
                    "après un premier résultat.")
        suite = ("" if conf or r.get("t3_confirmatoire") else
                 " Le test qui compte sera refait sur les prochaines données d'insertion, avec de nouveaux tirages.")
        return (f"<p>{tete} Avec les poids tirés au hasard {nb(t3['tirages'])} fois, {pct(t3['meme_classe'])} des formations "
                f"gardent leur niveau le plus probable et {pct(t3['deux_classes'])} changent de deux niveaux ou plus.{mes} Il en "
                f"faudrait au moins {pct(R38.T3_SAME)} au même niveau. {verdict}{suite}</p>")

    t3_txt = "".join(t3_para(x, conf) for x, conf in ((r.get("t3_confirmatoire"), True), (r.get("t3"), False)) if x)
    k = r.get("plancher_abaisse", 0)
    plancher = ("Le veto les classe déjà plus bas : ce plancher ne change le niveau d'aucune." if not k else
                f"Ce plancher abaisse le niveau de {nb(k)} d'entre elles.")
    paires = r["paires"]
    gele = ("Ils sont gelés : la règle les garde tels quels, même quand les données changent." if r["profils_geles"] else
            "Ils ne sont pas encore gelés.")
    prof_rows = []
    for lvl, crit in sorted(r["profils"].items()):
        for k, b in sorted(crit.items()):
            vals = " ; ".join(fr(x, 3) if k == "c3" else fr(x, 1) for x in b)
            prof_rows.append(f'<tr><th scope="row" data-label="Niveau de sortie">{esc(lvl.replace('+', ' + '))}</th>'
                             f'<td data-label="Critère">{esc(noms[k])}</td><td data-label="Profils b1 à b4">{vals}</td></tr>')
    mill = r.get("base_bts_millesimes") or []
    bts_base = (f"Pour les BTS, Inserjeunes ne publie que le millésime « {esc(' » et « '.join(mill))} » : leurs profils viennent de "
                f"ce millésime. " if mill else "")
    cr = r["croise"]
    anciens = [k for k in ("tres_robuste", "robuste", "moyenne", "plus_exposee", "tres_exposee", "entre")
               if any(x.startswith(k + "|") for x in cr)]
    head = "".join(f'<th scope="col">{esc(R38_MOTS[c])}</th>' for c in R38.CLASSES[::-1])
    body = "".join(f'<tr><th scope="row" data-label="Niveau affiché aujourd\'hui">{esc(R38_MOTS[a])}</th>' + "".join(
        f'<td data-label="{esc(R38_MOTS[c])}">{nb(cr.get(a + "|" + c, 0))}</td>' for c in R38.CLASSES[::-1]) + "</tr>"
        for a in anciens)
    ecarts = "".join(f"<li>{esc(R38_ECARTS_COURT[k])}</li>" for k in r["ecarts"])
    return f"""<h3>La prochaine règle de classement, calculée en ombre</h3>
<p>Le cahier des charges demande de classer une formation sur trois critères, avec des données publiques :</p>
<ul><li>l'emploi stable après la formation ({pct(R38.W['c1'])} du poids) ;</li>
<li>le salaire ({pct(R38.W['c2'])}), sauf pour les BTS et les BUT, faute de salaire publié : les deux autres critères
pèsent alors autant l'un que l'autre ;</li>
<li>l'éventail des métiers proches où l'on peut changer de voie ({pct(R38.W['c3'])}).</li></ul>
<p>Une formation est jugée pour tous ceux qui y entrent, pas seulement pour ses diplômés.</p>
<p>Cette règle est calculée à côté du calcul actuel. Elle ne change aucun niveau affiché.</p>
<p>{nb(n)} formations sur {nb(r['formations'])} ont un niveau avec cette règle. Les autres n'en ont pas, faute de chiffres :</p>
<ul>{raisons}</ul>
<p>Chaque chiffre incertain est tiré au hasard {nb(r['tirages'])} fois. Un niveau est donné seul quand il sort au moins
{pct(R38.AFFICHE)} des fois. Sinon, la page dirait « entre » deux niveaux : c'est le cas de {pct(r['entre'])} des formations.
Part des formations dont le niveau serait donné seul : {seuils}.</p>
{largeur}
<p>Parmi les formations classées, part de chaque niveau donné seul :</p>
<ul>{parts}</ul>
<p>{nb(r['plancher'])} formations ont un salaire ou un éventail de métiers trop souvent sous le premier profil. La règle les
bloque à « Dans la moyenne » au plus. {plancher}</p>
<p>Deux formations sont rangées l'une avant l'autre quand cela se vérifie dans au moins {pct(R38.ORDRE)} des tirages :
{pct(paires['ordonnees'])} des paires le sont.</p>
<p>Corrélations entre les critères, de −1 à 1 : {cphr}. {fusion}</p>
{t3_txt}
<details class="more-card"><summary>Les profils qui séparent les niveaux</summary>
<p>Les profils sont les 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles des formations dont les chiffres viennent des promotions 2019 à 2021. {bts_base}{gele}
Empreinte SHA-256 : <code class="empreinte">{esc(r['profils_empreinte'])}</code>.</p>
<table class="stack"><thead><tr class="stack-head"><th scope="col">Niveau de sortie</th><th scope="col">Critère</th>
<th scope="col">Profils b1 à b4</th></tr></thead><tbody>{"".join(prof_rows)}</tbody></table></details>
<details class="more-card"><summary>Le niveau d'aujourd'hui et celui de la nouvelle règle</summary>
<p>Nombre de formations, selon leur niveau affiché aujourd'hui (en ligne) et le niveau le plus probable avec la nouvelle règle
(en colonne).</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Niveau affiché aujourd'hui</th>{head}</tr></thead>
<tbody>{body}</tbody></table></div></details>
<details class="more-card"><summary>Là où les données publiques ne suivent pas le document déposé</summary>
<ul>{ecarts}</ul>
<p>La sensibilité globale (indices de Sobol), la variante de transition et la variante géométrique ne sont pas encore
calculées.</p></details>"""



# pre-registration v4, SHADOW: the formations without an own figure (r4_ombre), sentences follow the figures
R4_VOIES = {"propre": "un chiffre propre (règle ci-dessus)", "ecole": "une école : son propre chiffre d'insertion",
            "licence_regle": "une licence rattachée à sa discipline par une règle validée",
            "emprunt_bts": "un BTS : chiffre emprunté aux BTS de même intitulé",
            "metiers": "lu par les métiers de sortie"}
R4_RAISONS = {
    **{f"ecole_{k}": f"école : {v}" for k, v in {
        "niveau_non_prevu": "niveau de sortie sans type de diplôme prévu", "non_rattachee": "école non identifiée",
        "plusieurs_lignes": "deux types de diplôme possibles, aucun n'est choisi",
        "insersup_absent": "l'école ne publie pas ce diplôme dans InserSup", "insersup_masque": "chiffre de l'école masqué",
        "national_absent": "chiffre national absent", "sans_metiers": "aucun métier documenté",
        "sans_profils": "pas encore de profils pour ce niveau"}.items()},
    "bts_sans_pairs": "BTS : moins de 3 BTS classés de même intitulé", "bts_incomplet": "BTS : chiffre national ou métiers absents",
    "bts_emprunt_non_valide": "BTS : l'emprunt n'a pas passé son contrôle",
    "sans_metiers": "aucun métier documenté", "niveau_sortie_inconnu": "niveau de sortie inconnu",
    "metiers_sans_chiffre": "aucun de ses métiers n'a de chiffre de la Dares",
    "test_niveau_non_passe": "la lecture par les métiers n'a pas passé son test pour ce niveau",
    "methode_non_lue": "la lecture par les métiers n'a pas passé son test pour ce type de débouchés",
    "metiers_salaire": "aucun salaire publié pour ses métiers", "autre": "autre raison",
    **{k: v for k, v in R38_RAISONS.items()},
}
R4_METHODES = {"direct": "métiers du diplôme", "poursuite": "métiers des masters suivis", "famille": "métiers de la famille de formations"}
R4_ECARTS = dict(R4.ECARTS)


def _r4_verdict(passe: bool, n: int) -> str:
    return "Le test est réussi." if passe else ("Le test n'est pas réussi : cette lecture n'est pas utilisée." if n else
                                                "Trop peu de formations pour faire le test.")


def emprunts_html() -> str:
    r = R4.ombre()
    if not r or r.get("absent") is not None or not r.get("formations"):
        return ""
    unknown = [k for k in r["raisons"] if k not in R4_RAISONS] + [k for k in r["par_voie"] if k not in R4_VOIES] + \
        [k for k in r["ecarts"] if k not in R4_ECARTS]
    if unknown:
        raise ValueError(f"pre-registration v4: reason, route or gap without a sentence: {unknown}")
    voies = "".join(f"<li>{esc(R4_VOIES[k])} : {nb(r['par_voie'][k])}</li>" for k in R4_VOIES if k in r["par_voie"])
    sans = r["formations"] - r["avec_classe"]
    raisons = "".join(f"<li>{esc(R4_RAISONS[k])} : {nb(v)}</li>" for k, v in sorted(r["raisons"].items(), key=lambda x: -x[1]))
    b = r["controle_bts"]
    if b.get("testes"):
        bts = (f"<p>Contrôle de l'emprunt : {nb(b['testes'])} BTS classés ont au moins {R4.K_PAIRS} BTS classés de même intitulé. "
               f"Chacun est retiré à son tour et classé avec ses pairs. La fourchette contient son niveau pour {pct(b['contenance'])} "
               f"d'entre eux.</p><p>Il en faut au moins {pct(R4.CONTENANCE)}, et {fr(100 * R4.GAIN, 0)} points de plus que la "
               f"fourchette des deux niveaux les plus fréquents ({pct(b['contenance_naive'])}). {_r4_verdict(b['passe'], 1)}</p>"
               f"<p>Largeurs mesurées : ± {fr(b['largeur_poursuite'], 1)} points pour la poursuite d'études, "
               f"± {fr(b['largeur_emploi'], 1)} points pour l'emploi stable.</p>")
    else:
        bts = "<p>Aucun BTS classé n'a assez de pairs : l'emprunt n'est pas contrôlé, il n'est pas utilisé.</p>"
    rows = []
    for lvl, t in sorted(r["test_metiers"].items()):
        rows.append(f'<tr><th scope="row" data-label="Niveau de sortie">{esc(lvl.replace("+", " + "))}</th>'
                    f'<td data-label="Formations testées">{nb(t["formations"])}</td>'
                    f'<td data-label="Fourchette juste">{pct(t["contenance"]) if t.get("contenance") is not None else "—"}</td>'
                    f'<td data-label="Fourchette naïve">{pct(t["contenance_naive"]) if t.get("contenance_naive") is not None else "—"}</td>'
                    f'<td data-label="Résultat">{"réussi" if t["passe"] else "pas réussi"}</td></tr>')
        for m, v in sorted((t.get("methodes") or {}).items()):
            rows.append(f'<tr><th scope="row" data-label="Niveau de sortie">{esc(lvl.replace("+", " + "))}, '
                        f'{esc(R4_METHODES.get(m, m))}</th><td data-label="Formations testées">{nb(v["formations"])}</td>'
                        f'<td data-label="Fourchette juste">{pct(v["contenance"])}</td>'
                        f'<td data-label="Fourchette naïve">{pct(v["contenance_naive"])}</td>'
                        f'<td data-label="Résultat">{"lue" if v["lue"] else "non lue"}</td></tr>')
    p5 = r.get("profils_bac5")
    bac5 = ("<p>Aucun profil bac + 5 : trop peu d'écoles ont un chiffre des promotions 2019 à 2021.</p>" if not p5 else
            f"<p>Les profils bac + 5 viennent de {nb(r['base_bac5'])} formations d'écoles. "
            + ("Ils sont gelés." if r.get("profils_bac5_geles") else "Ils ne sont pas encore gelés.")
            + f" Empreinte SHA-256 : <code class=\"empreinte\">{esc(r['profils_bac5_empreinte'])}</code>.</p>"
            + ("<p>Les quatre seuils du critère 3 ont la même valeur : ce critère ne sépare pas les écoles bac + 5.</p>"
               if p5 and len(set(p5.get("c3") or [])) == 1 else ""))
    conf = {"en_attente": "Le test qui confirmera l'emprunt des BTS attend le prochain millésime d'Inserjeunes."}.get(
        r.get("confirmatoire"), "")
    ecarts4 = "".join(f"<li>{esc(R4_ECARTS[k])}</li>" for k in r["ecarts"])
    regles = r.get("licence_regles") or {}
    if regles:
        from . import success as SU
        d = r.get("licence_regles_validees") or ""
        quand = f"le {int(d[8:10])} {MOIS[int(d[5:7]) - 1]} {d[:4]}" if len(d) == 10 else "à une date non enregistrée"
        srcs = r.get("licence_regles_sources") or {}
        par = {"master": "comme le master du même nom", "licence": "classement de la licence par le ministère"}
        lic = (f"<p>Licences publiques sans discipline dans les chiffres de réussite, rattachées par une règle validée {quand}. "
               "Chaque règle suit un classement du ministère : celui de la licence elle-même, ou celui du master du même nom. "
               "Une double mention n'est rattachée que si le ministère lui donne une seule discipline.</p><ul>"
               + "".join(f"<li>{esc(t)} : {esc(SU.DISCIPLINES[v][1])}"
                         + (f" ({esc(par[srcs[t]])})" if srcs.get(t) in par else "") + "</li>"
                         for t, v in sorted(regles.items()))
               + "</ul>")
    else:
        lic = "<p>Aucune licence publique sans discipline n'est encore rattachée : aucune règle n'est validée.</p>"
    return f"""<h3>Les formations sans chiffre propre, calculées en ombre</h3>
<p>La règle ci-dessus ne classe que les formations qui ont leurs propres chiffres. Le document déposé le 7 décembre 2026
(version 4) prévoit trois autres lectures. Chacune a un test fixé avant son calcul.</p>
<p>Un niveau emprunté ou lu par les métiers est toujours donné « entre » deux niveaux, jamais seul.</p>
<p>{nb(r['avec_classe'])} formations sur {nb(r['formations'])} ont un niveau en ombre :</p>
<ul>{voies}</ul>
<p>{nb(sans)} n'en ont pas :</p>
<ul>{raisons}</ul>
{bts}
<p>{conf}</p>
<details class="more-card"><summary>Le test de la lecture par les métiers</summary>
<p>Les métiers de sortie sont lus avec deux chiffres de la Dares de 2023 à 2025 : la part des emplois en CDI et le salaire
médian de leur famille de métiers. Leur rang parmi les formations classées du même niveau donne le même rang pour l'emploi stable
et pour le salaire.</p>
<p>Le test cache un cinquième des formations classées, toujours par intitulé entier, et les lit ainsi. La fourchette doit
contenir leur vrai niveau pour au moins {pct(R4.CONTENANCE)} d'entre elles, et {fr(100 * R4.GAIN, 0)} points de plus que la
fourchette naïve.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Niveau de sortie</th>
<th scope="col">Formations testées</th><th scope="col">Fourchette juste</th><th scope="col">Fourchette naïve</th>
<th scope="col">Résultat</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
{bac5}</details>
<details class="more-card"><summary>Les licences rattachées par une règle</summary>
{lic}</details>
<details class="more-card"><summary>Ce que les données publiques ne permettent pas</summary>
<ul>{ecarts4}</ul></details>"""


# backtest T1-p (pre-registration v5): the published minimum detectable effect, then the test; sentences follow the files
T1P_DIR = Path(__file__).resolve().parents[1] / "docs" / "robustesse"
T1P_NOMS = {"tendance": "la tendance depuis 2004 prolongée", "metiers2022": "« Les métiers en 2022 » seul",
            "reference": "la formule publiée recalculée avec les sources de 2015", "poids_egaux": "les trois sources à poids égaux"}


# pre-registration v8 (owner, 2026-12-10), SHADOW: every figure read from r8_ombre, every sentence follows the figures and the
# module's thresholds (V8.AUC_MIN, V8.AFFLUX_RHO_MIN, V8.SEUIL_CLASSE, V8.CONV_TOL)
V8_GROUPES = {"technologie": "Technologie : l'IA s'accélère ou non",
              "macro": "Économie : transition bas carbone ou non",
              "mesure": "Mesure : codes de métier, poids des débouchés",
              "structure": "Structure : poids du calcul, mesure de l'IA retenue"}


def v8_html() -> str:
    r = V8.stored()
    if not r or r.get("absent"):
        return ""
    out = ["<h3>Passerelles, afflux de diplômés et simulations</h3>",
           "<p>Ces trois calculs suivent le pré-enregistrement 8. Ils sont faits à côté : aucun niveau affiché ne change.</p>"]
    pa = r.get("passerelles") or {}
    va = pa.get("validite") or {}
    seuil = fr(V8.AUC_MIN)
    out.append("<h4>Les passerelles entre métiers</h4>")
    if va.get("auc") is None:
        out.append("<p>La distance de compétences n'a pas pu être mesurée.</p>")
    elif not va.get("ok"):
        out.append(f"<p>Deux métiers sont proches quand leurs fiches ROME partagent beaucoup de compétences. Cette distance ne sépare "
                   f"pas assez les passerelles que France Travail indique des autres paires de métiers : {fr(va['auc'])}, pour un "
                   f"seuil de {seuil}. Les passerelles par la distance ne sont donc pas calculées.</p>")
    else:
        out.append(f"<p>Deux métiers sont proches quand leurs fiches ROME partagent beaucoup de compétences. Cette distance sépare "
                   f"bien les passerelles que France Travail indique des autres paires de métiers : {fr(va['auc'])} sur 1, pour un "
                   f"seuil de {seuil} ({nb(va['liees'])} passerelles comparées à autant de paires tirées au hasard).</p>")
        if pa.get("rho_metiers") is not None:
            out.append(f"<p>Chaque famille de métiers compte alors selon sa distance, et plus seulement si France Travail la cite. "
                       f"Calculée pour {nb(pa['n_metiers'])} métiers, cette mesure se compare à celle du classement en cinq "
                       f"niveaux : corrélation de rangs {_corr(pa['rho_metiers'])} pour les métiers, "
                       f"{_corr(pa['rho_formations'])} pour les formations.</p>")
        if pa.get("hors_mobilites_mediane") is not None:
            out.append(f"<p>Pour un métier sur deux, au moins {pct(pa['hors_mobilites_mediane'])} de cette mesure vient de familles "
                       "que France Travail ne cite pas comme passerelles.</p>")
    out.append("<p class=\"muted small\">Ce qui manque : le coût réel d'un changement de métier n'est pas estimé, faute de "
               "changements observés publics ; l'éloignement géographique et les sorties subies ne sont pas comptés.</p>")
    af = r.get("afflux") or {}
    out.append("<h4>L'afflux de diplômés vers chaque famille de métiers</h4>")
    if af.get("rho") is None:
        out.append("<p>L'afflux n'a pas pu être calculé.</p>")
    else:
        cov = (f" {pct(af['couverture'])} des {nb(af['admis'])} admis de la campagne {af['campagne']} sont dans une formation dont "
               "les métiers sont connus." if af.get("couverture") is not None else "")
        if af.get("ok"):
            out.append(f"<p>Les admis de Parcoursup sont répartis entre les métiers où mènent leurs formations, puis rapportés aux "
                       f"postes à pourvoir chaque année. Ce flux suit les jeunes débutants que « Les métiers en 2030 » attend dans "
                       f"chaque famille : corrélation de rangs {_corr(af['rho'])}, pour un seuil de "
                       f"{fr(V8.AFFLUX_RHO_MIN)}, sur {nb(af['n_familles_rho'])} familles.{cov}</p>"
                       "<p>Seul le rang de chaque famille est calculé, jamais un « trop » ou un « pas assez » de diplômés : un admis "
                       "n'est pas un diplômé, et Parcoursup ne compte pas toutes les entrées des jeunes dans un métier.</p>")
        else:
            out.append(f"<p>Les admis de Parcoursup sont répartis entre les métiers où mènent leurs formations. Ce flux ne suit pas "
                       f"assez les jeunes débutants que « Les métiers en 2030 » attend : corrélation de rangs "
                       f"{_corr(af['rho'])}, pour un seuil de {fr(V8.AFFLUX_RHO_MIN)}. L'afflux n'est donc pas classé.{cov}</p>")
    so = r.get("sobol") or {}
    out.append("<h4>Ce qui fait bouger le niveau : les simulations</h4>")
    if not so.get("calcule"):
        out.append("<p>Le calcul de contrôle ne redonne pas les scores publiés : les simulations ne sont pas faites.</p>")
        return "\n".join(out)
    med = so["medianes"]
    rows = "".join(f'<tr><th scope="row" data-label="Groupe">{esc(V8_GROUPES[g])}</th>'
                   f'<td data-label="Effet seul">{pct(max(med[g]["S1"], 0))}</td>'
                   f'<td data-label="Effet total">{pct(max(med[g]["ST"], 0))}</td></tr>' for g in V8.GROUPES)
    big = max(V8.GROUPES, key=lambda g: med[g]["ST"])
    cl = so["classes"]
    dep = so.get("dependantes") or 0
    dep_p = (f"<p>Pour {pct(dep)} des formations, la structure du calcul pèse plus que tout le reste : leur niveau dépend surtout "
             "de choix de méthode. Le cahier des charges les appelle « dépendantes de la méthode ».</p>" if dep > 0 else
             "<p>Pour aucune formation la structure du calcul ne pèse plus que le reste.</p>")
    conf = ("<p>Ces chiffres sont à confirmer : ils bougent encore entre la moitié et la totalité des simulations.</p>"
            if so.get("a_confirmer") else "")
    out.append(f"""<p>Le niveau d'une formation dépend d'hypothèses. Nous les faisons varier ensemble, en quatre groupes, et
mesurons la part des écarts que chaque groupe explique. Le groupe qui pèse le plus, en médiane : {esc(V8_GROUPES[big].split(' :')[0])}.</p>
{dep_p}
<p>Sur {nb(cl['tirages'])} tirages de toutes ces hypothèses, {pct(cl['seul'])} des formations gardent un même niveau au moins
{pct(V8.SEUIL_CLASSE)} du temps ; {pct(cl['entre'])} sont entre deux niveaux. Pour {pct(cl['differe'])}, le niveau ainsi lu n'est pas
celui affiché.</p>
{conf}<details class="more-card"><summary>La part de chaque groupe</summary>
<table class="stack"><thead><tr class="stack-head"><th scope="col">Groupe d'hypothèses</th><th scope="col">Effet seul</th>
<th scope="col">Effet total</th></tr></thead><tbody>{rows}</tbody></table>
<p>Médianes sur {nb(so['avec_indice'])} formations. L'effet seul compte ce qu'un groupe explique à lui seul, l'effet total ajoute
ce qu'il explique avec les autres. Deux groupes du cahier des charges restent vides, faute de données publiques : la démographie
(départs à la retraite, immigration) et les comportements des candidats.</p>
<p class="muted small">Indices de Sobol par groupe (Saltelli 2010, Jansen), {nb(so['base'])} points de base,
{nb(so['evaluations'])} calculs, graine {so['graine']}. Règles fixées avant le calcul : pré-enregistrement 8. Un écart à ce
texte : l'effet seul est calculé sur les résultats centrés sur leur moyenne, comme le fait la bibliothèque SALib. Ce choix a été
fait après un premier calcul complet, dont l'effet seul était trop bruité ; il ne change pas ce que l'indice mesure, seulement sa
précision.</p></details>""")
    return "\n".join(out)


def _t1p_json(nom: str) -> dict | None:
    f = T1P_DIR / nom
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    except (OSError, ValueError):
        return None


def _gain(x: float | None) -> str:
    return "jamais atteint" if x is None else fr(100 * x, 1) + " %"


SOCLE_FILIERES = {"Licence": "Licence", "Licence_Las": "L.AS", "BUT": "BUT", "BTS": "BTS", "Ecole d'Ingénieur": "Écoles d'ingénieurs",
                  "Ecole de Commerce": "Écoles de commerce", "PASS": "PASS", "IFSI": "Instituts de soins infirmiers",
                  "EFTS": "Formations du travail social", "Autre formation": "Autres formations",
                  "CPGE": "Classes préparatoires"}
SOCLE_SEPT = {"series_dares": "Les séries d'emploi par famille de la Dares sont téléchargeables",
              "metiers_2030": "Les données de « Les métiers en 2030 » sont téléchargeables",
              "api_france_travail": "L'API « Marché du travail » de France Travail donne la tension et le salaire proposé",
              "insee_postes": "Les fichiers Postes et Salariés de l'Insee sont en téléchargement libre",
              "indices_dates": "Les indices d'Eloundou, de Felten et de l'Anthropic Economic Index sont datés",
              "code_reference": "Le code du modèle publié est disponible",
              "lift_unite_eec": "Les fichiers détail de l'enquête Emploi existent depuis 2007"}


def socle_html() -> str:
    r = R11.stored()
    if not r:
        return ""
    out = ["<h3>Le socle du cahier des charges révisé : quelles formations ont un chiffre d'insertion</h3>",
           "<p>Le cahier des charges révisé part d'un fait observable. C'est la part des sortants d'une formation en emploi stable, "
           "30 mois après leur sortie. Ce calcul suit le pré-enregistrement 11. Il est fait à côté : aucun niveau affiché ne "
           "change.</p>"]
    if r.get("absent"):
        out.append("<p>Les fichiers d'insertion ou ceux du LIFT manquent : le socle n'est pas calculé.</p>")
        return "\n".join(out)
    if r.get("schema"):
        out.append(f"<p>Un fichier n'a plus les colonnes attendues ({esc(', '.join(r['schema']))}). Le socle n'est donc pas "
                   "calculé, comme prévu.</p>")
        return "\n".join(out)
    cv = r["couverture"]
    d = r.get("dates") or {}
    if cv.get("couverture") is not None:
        verdict = ("Ce seuil est atteint : la couverture permet une première édition." if cv["edition_possible"]
                   else "Ce seuil n'est pas atteint : la couverture ne permet pas encore une première édition.")
        out.append(f"<p>{pct(cv['couverture'])} des {nb(cv['admis'])} admis de la campagne {esc(r.get('campagne'))} sont dans une "
                   "formation qui a son propre chiffre. Les classes préparatoires ne sont pas comptées. Le seuil fixé à "
                   f"l'avance est de {pct(cv['seuil'])}. {verdict}</p>")
        out.append(f"<p>{pct(cv['appariement'])} des admis sont dans une formation reliée à une ligne d'InserSup ou d'InserJeunes, "
                   f"avec ou sans chiffre. {nb(cv['lies_sans_chiffre']['formations'])} formations reliées n'ont pas de chiffre : "
                   "la ligne est masquée ou publiée en plusieurs parties.</p>")
        rows = []
        for k, g in sorted(cv["par_filiere"].items(), key=lambda kv: -kv[1]["admis"]):
            part = pct(g["part"]) if g.get("part") is not None else "—"
            rows.append(f"<tr><td data-label=\"Filière\">{esc(SOCLE_FILIERES.get(k, k))}</td>"
                        f"<td data-label=\"Formations avec un chiffre\">{nb(g['couvertes'])} sur {nb(g['formations'])}</td>"
                        f"<td data-label=\"Part des admis\">{part}</td></tr>")
        out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Filière</th>"
                   "<th>Formations avec un chiffre</th><th>Part des admis</th></tr></thead><tbody>"
                   + "".join(rows) + "</tbody></table></div>")
        ph = cv["par_horizon"]
        out.append(f"<p>Le chiffre se lit à 30 mois pour {pct(ph['30'])} des admis, à 18 ou 24 mois pour {pct(ph['18_24'])}, "
                   f"à 12 mois pour {pct(ph['12'])}. Un BTS se lit toujours à 12 mois : InserJeunes ne publie pas plus loin.</p>")
        if cv.get("variante_tous_but") is not None:
            out.append(f"<p>Si un BUT sans chiffre propre prenait celui de tous les BUT de son université, la couverture serait de "
                       f"{pct(cv['variante_tous_but'])}. Ce n'est pas la règle : cette ligne n'est pas le diplôme.</p>")
    na = r.get("national")
    if na:
        ok = "Le contrôle est réussi." if na["ok"] else "Le contrôle échoue."
        out.append(f"<p>Contrôle des fichiers : le taux d'emploi salarié à {na['h']} mois des masters, promotion {esc(na['promo'])}, "
                   f"recalculé depuis les {nb(na['lignes'])} établissements, vaut {fr(na['recalcule'])} %. Le ministère publie "
                   f"{fr(na['publie'])} %. L'écart toléré est de {fr(R11.NAT_TOL, 1)} point. {ok}</p>")
    p2, p3 = r.get("passage2") or {}, r.get("passage3") or {}
    if p2.get("part_admis") is not None:
        out.append(f"<p>Table de passage vers les familles de métiers : {pct(p2['part_admis'])} des admis sont dans une formation "
                   f"dont les métiers se répartissent entre les {nb(p2['familles'])} familles atteintes. "
                   f"{nb(p2['rome_absents'])} codes métier sur {nb(p2['romes'])} manquent dans les tables du LIFT.</p>")
    if p3.get("n"):
        out.append(f"<p>Table de passage des professions : {nb(p3['trouvees'])} professions sur {nb(p3['n'])} trouvent leur "
                   "famille de métiers.</p>")
    pa = r.get("paires") or {}
    etat = pa.get("etat")
    if etat == "reussi" or etat == "echoue":
        lo, hi = pa["ic"]
        out.append(f"<p>Vérification à la main : {nb(pa['oui'])} paires exactes sur {nb(pa['n'])} (entre {pct(lo)} et "
                   f"{pct(hi)} avec 95 % de confiance). Il en fallait {nb(R11.PAIRES_OK)}. "
                   + ("Le rattachement est accepté.</p>" if etat == "reussi" else "Le rattachement est refusé.</p>"))
    elif etat == "en_attente":
        out.append(f"<p>Vérification à la main : {nb(pa['n'])} paires formation et ligne d'insertion, tirées au hasard, attendent "
                   f"leur vérification. Il en faudra {nb(R11.PAIRES_OK)} exactes.</p>")
    else:
        out.append(f"<p>Vérification à la main : les {nb(R11.N_PAIRES)} paires ne sont pas encore tirées.</p>")
    st = ((r.get("sept") or {}).get("etats") or {})
    if st:
        items = "".join(f"<li>{esc(SOCLE_SEPT[k])} : {'vérifié' if st.get(k) == 'faite' else 'à vérifier'}.</li>" for k in R11.SEPT)
        out.append(f"<p>Les sept vérifications demandées avant tout calcul :</p><ul>{items}</ul>")
    out.append("<p class=\"muted small\">Ce que le socle ne suit pas à la lettre : "
               + " ".join(esc(t) for _, t in R11.ECARTS) + "</p>")
    if d:
        out.append(f"<p class=\"muted small\">Données lues : InserSup {esc(d.get('insersup'))}, InserJeunes "
                   f"{esc(d.get('inserjeunes'))}, LIFT livré le {esc(d.get('lift'))}.</p>")
    return "\n".join(out)


ECHELLE_FAMILLES = {"bts": "BTS", "but": "BUT", "licence": "Licences et L.AS", "ingenieur": "Écoles d'ingénieurs",
                    "commerce": "Écoles de commerce", "ecoles": "Écoles d'ingénieurs et de commerce"}
ECHELLE_CEREQ = {"Licence professionnelle": "licence professionnelle", "Licence générale": "licence générale",
                 "Master LMD": "master", "Diplôme d'ingénieurs": "diplôme d'ingénieur",
                 "Diplôme visé niveau bac + 5 grade master": "diplôme d'école de commerce (bac + 5)"}


def echelle_html() -> str:
    """v12: one figure for every formation, its level and its confidence; sentences follow the stored figures."""
    r = R12.stored()
    if not r:
        return ""
    out = ["<h3>Un chiffre pour chaque formation : l'échelle de confiance</h3>",
           "<p>Le pré-enregistrement 12 cherche un chiffre d'emploi stable pour chaque formation, prépas comprises. Chaque chiffre "
           "dit d'où il vient. Quatre niveaux sont essayés dans l'ordre. Un niveau n'est utilisé que s'il réussit son test fixé à "
           "l'avance. Rien de ce que lit un élève ne change.</p>"]
    if r.get("absent"):
        out.append("<p>Le socle n'est pas calculé : l'échelle ne l'est pas non plus.</p>")
        return "\n".join(out)
    t = r["tests"]
    cv = r["couverture"]
    out.append("<p>Niveau A : la formation a son propre chiffre publié. La confiance est élevée à 30 mois, moyenne à 18 ou 24 "
               "mois, réduite à 12 mois.</p>")
    for k, nom in (("B1", "Un BUT sans chiffre prend celui de tous les BUT de son université."),
                   ("B2", "Un BTS sans chiffre prend la médiane des BTS de même intitulé, dans l'académie, sinon la région, "
                          "sinon la France.")):
        b = t[k]
        if not b.get("n"):
            out.append(f"<p>Niveau B, règle {k} : {nom} Aucune formation ne permet de la tester.</p>")
            continue
        gain = "c'est le cas" if b["accepte"] else "ce n'est pas le cas"
        verdict = "La règle est retenue." if b["accepte"] else "La règle n'est pas retenue."
        out.append(f"<p>Niveau B, règle {k} : {nom} Testée sur {nb(b['n'])} formations qui ont leur chiffre, elle se trompe en "
                   f"moyenne de {fr(b['eam'])} points. La médiane nationale se trompe de {fr(b['eam_naive'])} points. Il fallait "
                   f"faire au moins {pct(1 - R12.B_RATIO)} mieux : {gain}. {verdict}</p>")
    rows = []
    for fam, c in t["C"].items():
        ok = "oui" if c.get("accepte") else "non"
        rows.append(f"<tr><td data-label=\"Famille\">{esc(ECHELLE_FAMILLES.get(fam, fam))}</td>"
                    f"<td data-label=\"Formations testées\">{nb(c.get('n') or 0)}</td>"
                    f"<td data-label=\"Dans la fourchette à 80 %\">{pct(c['couv80']) if c.get('couv80') is not None else '—'}</td>"
                    f"<td data-label=\"Dans la fourchette à 50 %\">{pct(c['couv50']) if c.get('couv50') is not None else '—'}</td>"
                    f"<td data-label=\"Erreur moyenne\">{fr(c['eam']) + ' pts' if c.get('eam') is not None else '—'}</td>"
                    f"<td data-label=\"Erreur de la médiane\">{fr(c['eam_naive']) + ' pts' if c.get('eam_naive') is not None else '—'}</td>"
                    f"<td data-label=\"Retenu\">{ok}</td></tr>")
    lo80, hi80 = R12.C_COUV80
    lo50, hi50 = R12.C_COUV50
    out.append("<p>Niveau C : un modèle estime le chiffre à partir des formations du même type, de la même discipline, du même "
               "établissement et de la même région. On le teste en cachant un établissement sur cinq. Sa fourchette à 80 % doit "
               f"contenir entre {pct(lo80)} et {pct(hi80)} des valeurs publiées. Celle à 50 % doit en contenir entre {pct(lo50)} et "
               f"{pct(hi50)}. Il doit aussi se tromper moins que la médiane. Une famille trop petite, moins de "
               f"{nb(R12.C_MIN_UNITES)} formations, n'est pas testée.</p>")
    out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Famille</th>"
               "<th>Formations testées</th><th>Dans la fourchette à 80 %</th><th>Dans la fourchette à 50 %</th>"
               "<th>Erreur moyenne</th><th>Erreur de la médiane</th><th>Retenu</th></tr></thead><tbody>"
               + "".join(rows) + "</tbody></table></div>")
    d = t["D"]
    prow = []
    for p_ in d["paires"]:
        prow.append(f"<tr><td data-label=\"Diplôme\">{esc(ECHELLE_CEREQ.get(p_['type'], p_['type']))}</td>"
                    f"<td data-label=\"Céreq\">{fr(p_['cereq']) + ' %' if p_.get('cereq') is not None else '—'}</td>"
                    f"<td data-label=\"InserSup\">{fr(p_['insersup']) + ' %' if p_.get('insersup') is not None else '—'}</td>"
                    f"<td data-label=\"Écart\">{fr(p_['ecart']) + ' pts' if p_.get('ecart') is not None else '—'}</td></tr>")
    verdict = ("Le niveau D est retenu." if d["accepte"] else
               "Le niveau D n'est pas retenu : les deux sources ne mesurent pas la même chose à la même échelle.")
    out.append("<p>Niveau D : le chiffre national du Céreq pour le groupe de diplômes que la formation prépare. On le compare "
               "d'abord au chiffre national d'InserSup pour cinq diplômes. Il fallait au plus "
               f"{fr(R12.D_ECART_MAX, 0)} points d'écart pour {nb(R12.D_PAIRES_OK)} d'entre eux. "
               f"{nb(d['dans_marge'])} sur {nb(len(d['paires']))} {'y est' if d['dans_marge'] < 2 else 'y sont'}. {verdict}</p>")
    out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Diplôme</th><th>Céreq</th>"
               "<th>InserSup</th><th>Écart</th></tr></thead><tbody>" + "".join(prow) + "</tbody></table></div>")
    to, hc = cv["toutes"], cv["hors_cpge"]
    out.append(f"<p>Au total, {pct(to['total'])} des {nb(to['admis'])} admis, prépas comprises, sont dans une formation qui a un "
               f"chiffre : {pct(to['A'])} au niveau A, {pct(to['B'])} au niveau B, {pct(to['C'])} au niveau C, {pct(to['D'])} au "
               f"niveau D. Sans les prépas, c'est {pct(hc['total'])}.</p>")
    frows = []
    for k, g in sorted(cv["par_filiere"].items(), key=lambda kv: -kv[1]["formations"]):
        frows.append(f"<tr><td data-label=\"Filière\">{esc(SOCLE_FILIERES.get(k, k))}</td>"
                     + "".join(f"<td data-label=\"{lab}\">{nb(g[n])}</td>" for n, lab in
                               (("A", "Niveau A"), ("B", "Niveau B"), ("C", "Niveau C"), ("D", "Niveau D"), ("sans", "Sans chiffre")))
                     + "</tr>")
    out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Filière</th><th>Niveau A</th>"
               "<th>Niveau B</th><th>Niveau C</th><th>Niveau D</th><th>Sans chiffre</th></tr></thead><tbody>"
               + "".join(frows) + "</tbody></table></div>")
    if to.get("sans"):
        out.append(f"<p>{pct(to['sans'])} des admis restent sans chiffre. Ce n'est pas caché : les niveaux qui devaient les "
                   "couvrir n'ont pas réussi leur test.</p>")
    return "\n".join(out)


def echelle13_html() -> str:
    """v13 (exploratory): the second ladder; sentences follow the stored figures, never typed."""
    r = R13.stored()
    if not r:
        return ""
    out = ["<h3>Jusqu'à toutes les formations : l'échelle, version 13</h3>",
           "<p>Le pré-enregistrement 13 a été écrit après avoir vu les résultats de la version 12. Il est donc exploratoire. "
           "La version 12 reste calculée et publiée telle quelle. Rien de ce que lit un élève ne change.</p>"]
    if r.get("absent"):
        out.append("<p>Le socle n'est pas calculé : cette échelle ne l'est pas non plus.</p>")
        return "\n".join(out)
    t, cv = r["tests"], r["couverture"]
    out.append("<p>Trois choses changent. D'abord, le modèle du niveau C n'est plus refusé parce que ses fourchettes sont trop "
               f"larges. Sa fourchette à 80 % doit contenir au moins {pct(R13.C_COUV80_MIN)} des valeurs publiées. La fourchette "
               f"à 50 % doit en contenir au moins {pct(R13.C_COUV50_MIN)}. Il doit toujours se tromper moins que la médiane.</p>")
    out.append("<p>Ensuite, les écoles d'ingénieurs et de commerce forment une seule famille. Le type d'école y joue le rôle de la "
               "discipline.</p>")
    rows = []
    for fam, c in t["C"].items():
        ok = "oui" if c.get("accepte") else "non"
        rows.append(f"<tr><td data-label=\"Famille\">{esc(ECHELLE_FAMILLES.get(fam, fam))}</td>"
                    f"<td data-label=\"Formations testées\">{nb(c.get('n') or 0)}</td>"
                    f"<td data-label=\"Dans la fourchette à 80 %\">{pct(c['couv80']) if c.get('couv80') is not None else '—'}</td>"
                    f"<td data-label=\"Dans la fourchette à 50 %\">{pct(c['couv50']) if c.get('couv50') is not None else '—'}</td>"
                    f"<td data-label=\"Erreur moyenne\">{fr(c['eam']) + ' pts' if c.get('eam') is not None else '—'}</td>"
                    f"<td data-label=\"Erreur de la médiane\">{fr(c['eam_naive']) + ' pts' if c.get('eam_naive') is not None else '—'}</td>"
                    f"<td data-label=\"Retenu\">{ok}</td></tr>")
    out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Famille</th>"
               "<th>Formations testées</th><th>Dans la fourchette à 80 %</th><th>Dans la fourchette à 50 %</th>"
               "<th>Erreur moyenne</th><th>Erreur de la médiane</th><th>Retenu</th></tr></thead><tbody>"
               + "".join(rows) + "</tbody></table></div>")
    d = t["D"]
    if d.get("delta") is None:
        out.append("<p>Enfin, le niveau D devait corriger le chiffre du Céreq. Il manque un des cinq écarts : il n'est pas "
                   "retenu.</p>")
    else:
        verdict = "Le niveau D est retenu." if d["accepte"] else "Le niveau D n'est pas retenu."
        out.append("<p>Enfin, le chiffre du Céreq est corrigé. On lui retire l'écart médian avec InserSup, soit "
                   f"{fr(d['delta'])} points. On teste la correction en laissant de côté un diplôme à la fois. Il fallait rester à "
                   f"{fr(R13.D_ECART_MAX, 0)} points au plus pour {nb(R13.D_PAIRES_OK)} diplômes sur cinq. "
                   f"{nb(d['dans_marge'])} {'y est' if d['dans_marge'] < 2 else 'y sont'}. {verdict}</p>")
        if d["accepte"]:
            out.append(f"<p>La fourchette d'un chiffre du niveau D s'étend de {fr(d['demi_largeur'], 0)} points de chaque côté. "
                       "Ce choix sera confirmé quand le Céreq publiera Génération 2021 par diplôme, attendue en décembre 2027.</p>")
        prow = []
        for q_ in d["paires"]:
            prow.append(f"<tr><td data-label=\"Diplôme\">{esc(ECHELLE_CEREQ.get(q_['type'], q_['type']))}</td>"
                        f"<td data-label=\"Écart\">{fr(q_['ecart']) + ' pts' if q_.get('ecart') is not None else '—'}</td>"
                        f"<td data-label=\"Écart médian des quatre autres\">"
                        f"{fr(q_['delta_sans']) + ' pts' if q_.get('delta_sans') is not None else '—'}</td>"
                        f"<td data-label=\"Reste\">{fr(q_['residu']) + ' pts' if q_.get('residu') is not None else '—'}</td></tr>")
        out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Diplôme</th><th>Écart</th>"
                   "<th>Écart médian des quatre autres</th><th>Reste</th></tr></thead><tbody>" + "".join(prow)
                   + "</tbody></table></div>")
    to, hc = cv["toutes"], cv["hors_cpge"]
    out.append(f"<p>Au total, {pct(to['total'])} des {nb(to['admis'])} admis, prépas comprises, sont dans une formation qui a un "
               f"chiffre : {pct(to['A'])} au niveau A, {pct(to['B'])} au niveau B, {pct(to['C'])} au niveau C, {pct(to['D'])} au "
               f"niveau D. Sans les prépas, c'est {pct(hc['total'])}.</p>")
    frows = []
    for k, g in sorted(cv["par_filiere"].items(), key=lambda kv: -kv[1]["formations"]):
        frows.append(f"<tr><td data-label=\"Filière\">{esc(SOCLE_FILIERES.get(k, k))}</td>"
                     + "".join(f"<td data-label=\"{lab}\">{nb(g[n])}</td>" for n, lab in
                               (("A", "Niveau A"), ("B", "Niveau B"), ("C", "Niveau C"), ("D", "Niveau D"), ("sans", "Sans chiffre")))
                     + "</tr>")
    out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Filière</th><th>Niveau A</th>"
               "<th>Niveau B</th><th>Niveau C</th><th>Niveau D</th><th>Sans chiffre</th></tr></thead><tbody>"
               + "".join(frows) + "</tbody></table></div>")
    if to.get("sans"):
        out.append(f"<p>{pct(to['sans'])} des admis restent sans chiffre : les niveaux qui devaient les couvrir n'ont pas réussi "
                   "leur test.</p>")
    out.append("<p>Le niveau D reste une confiance faible. Il lit un chiffre national par groupe de diplômes, corrigé d'un seul "
               "écart médian.</p>")
    return "\n".join(out)


R14_VOIES_NOTE = {"2025-11": "prépas scientifiques", "2025-14": "prépas économiques", "2025-10": "prépas littéraires"}
R14_REGLES = {"proxy_mpsi": "MP2I lue comme la MPSI (créée en 2021, elle n'existe pas dans la cohorte suivie)",
              "proxy_ece": "ECG mathématiques appliquées lue comme l'ancienne ECE",
              "proxy_ecs": "ECG mathématiques approfondies lue comme l'ancienne ECS"}
R14_DEST = {"ingenieur": "Diplôme d'ingénieur", "commerce": "École de commerce (bac + 5, grade de master)", "master": "Master",
            "licence": "Licence générale"}


def echelle14_html() -> str:
    """v14 (exploratory): prépas and BPJEPS through published figures chained; sentences follow the stored figures."""
    r = R14.stored()
    if not r:
        return ""
    out = ["<h3>Les prépas et le BPJEPS : l'échelle, version 14</h3>",
           "<p>Le pré-enregistrement 14 a été écrit après avoir vu les sources et un premier calcul. Cette version est donc exploratoire. "
           "Les échelles des versions 12 et 13 restent calculées et publiées telles quelles. Rien de ce que lit un élève ne "
           "change.</p>"]
    if r.get("absent"):
        out.append("<p>L'échelle de la version 13 n'est pas rangée : cette échelle n'est pas calculée.</p>")
        return "\n".join(out)
    out.append("<p>Un niveau E, « chiffres publiés enchaînés », passe avant le niveau D. Il ne remplace jamais un chiffre des "
               f"niveaux A, B ou C. Sa confiance est « {esc(R14.CONFIANCE_E)} ».</p>")
    out.append("<p>Pour une prépa, le ministère publie où sont ses élèves quatre ans après leur entrée en 2019 : école "
               "d'ingénieurs, école de commerce, master, licence, autres études ou sortie. Chaque destination est lue au taux "
               "d'emploi stable national de son diplôme, 30 mois après. Une destination sans chiffre (ENS, école vétérinaire, IEP, "
               "école d'art, autres formations, sortants) compte pour 0 dans le bas de la fourchette et pour 100 dans le haut. "
               f"Une voie n'est retenue que si sa fourchette s'étend de {fr(R14.E_DEMI_MAX, 0)} points au plus de chaque côté.</p>")
    for note, err in sorted((r.get("erreurs") or {}).items()):
        out.append(f"<p>Source {esc(note)} non lue : {esc(err)}. Ses formations restent au niveau D.</p>")
    drows = []
    for k, d in (r.get("destinations") or {}).items():
        drows.append(f"<tr><td data-label=\"Destination\">{esc(R14_DEST.get(k, k))}</td>"
                     f"<td data-label=\"Promotion\">{esc(d['promo']) if d else '—'}</td>"
                     f"<td data-label=\"Emploi stable à 30 mois\">{fr(d['e1'], 1) + ' %' if d else '—'}</td></tr>")
    out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Destination</th><th>Promotion</th>"
               "<th>Emploi stable à 30 mois</th></tr></thead><tbody>" + "".join(drows) + "</tbody></table></div>")
    vrows = []
    for v, d in (r.get("voies") or {}).items():
        ok = "oui" if d.get("accepte") else "non"
        vrows.append(f"<tr><td data-label=\"Voie\">{esc(v)}</td>"
                     f"<td data-label=\"Source\">{esc(R14_VOIES_NOTE.get(d.get('note'), d.get('note')))}</td>"
                     f"<td data-label=\"Part sans chiffre\">{fr(d['inconnu'], 1) + ' %' if d.get('inconnu') is not None else '—'}</td>"
                     f"<td data-label=\"Fourchette\">{fr(d['bas'], 1) + ' à ' + fr(d['haut'], 1) + ' %' if d.get('bas') is not None else '—'}</td>"
                     f"<td data-label=\"De chaque côté\">{fr(d['demi_largeur'], 1) + ' pts' if d.get('demi_largeur') is not None else '—'}</td>"
                     f"<td data-label=\"Retenue\">{ok}</td></tr>")
    out.append("<div class=\"scroll\"><table class=\"stack\"><thead><tr class=\"stack-head\"><th>Voie</th><th>Source</th>"
               "<th>Part sans chiffre</th><th>Fourchette</th><th>De chaque côté</th><th>Retenue</th></tr></thead><tbody>"
               + "".join(vrows) + "</tbody></table></div>")
    out.append("<p>Trois voies d'aujourd'hui sont lues par une voie de la cohorte 2019.</p><ul>"
               + "".join(f"<li>{esc(t)}.</li>" for t in R14_REGLES.values()) + "</ul>")
    bp = r.get("bpjeps") or {}
    if bp:
        parts = [f"{esc(s)} : de {fr(d['bas'], 1)} à {fr(d['haut'], 1)} %" for s, d in sorted(bp.items())]
        out.append("<p>Pour un BPJEPS, l'enquête IDJEPS 2025 de l'INJEP donne le taux d'emploi des diplômés de mai 2023 à avril "
                   "2024, interrogés début 2025, et la nature de leur contrat. L'emploi stable compte les CDI et les indépendants ; "
                   "les contrats « autres » ne comptent que dans le haut de la fourchette. "
                   + " ; ".join(parts) + ". Ces diplômés sont interrogés de 9 à 20 mois après leur diplôme.</p>")
    ps, to, hc = r["passages"], r["couverture"]["toutes"], r["couverture"]["hors_cpge"]
    out.append(f"<p>{nb(ps['cpge'])} prépas et {nb(ps['bpjeps'])} BPJEPS passent du niveau D au niveau E, soit "
               f"{nb(ps['admis'])} admis. Au total, {pct(to['total'])} des {nb(to['admis'])} admis ont un chiffre : "
               f"{pct(to['A'])} au niveau A, {pct(to['B'])} au niveau B, {pct(to['C'])} au niveau C, {pct(to['E'])} au niveau E, "
               f"{pct(to['D'])} au niveau D. Sans les prépas, le niveau E couvre {pct(hc['E'])} des admis.</p>")
    out.append("<p>Une limite : les élèves de prépa vont souvent dans les écoles les plus sélectives, mais chaque destination est "
               "lue au chiffre national de son diplôme. La cohorte suivie est entrée en 2019 ; les admis de la dernière campagne "
               "ne sont pas suivis.</p>")
    return "\n".join(out)


def t1p_html() -> str:
    e = _t1p_json("edm-t1p.json")
    if not e:
        return ""
    unknown = [k for k in e["par_concurrent"] if k not in T1P_NOMS]
    if unknown:
        raise ValueError(f"T1-p: competitor without a name: {unknown}")
    lignes = "".join(f'<tr><th scope="row" data-label="Concurrent">{esc(T1P_NOMS[k])}</th>'
                     f'<td data-label="Gain minimal détectable">{_gain(v["edm"])}</td></tr>'
                     for k, v in sorted(e["par_concurrent"].items(), key=lambda kv: list(T1P_NOMS).index(kv[0])))
    seuil = fr(100 * T1.SEUIL_NON_CONCLUANT, 0) + " %"
    if e["edm"] is None:
        conclu = (f"<p>Sur la grille prévue, le test ne réussit jamais dans {pc(e['puissance_visee'])} des simulations contre "
                  "tous les concurrents. T1-p est donc déclaré non concluant, avant même de regarder ce qui s'est passé.</p>")
    elif e["non_concluant"]:
        conclu = (f"<p>Le plus grand de ces gains, {_gain(e['edm'])}, dépasse {seuil}. Comme prévu, T1-p est déclaré non "
                  "concluant, avant même de regarder ce qui s'est passé. Ses chiffres sont tout de même publiés.</p>")
    else:
        conclu = (f"<p>Le plus grand de ces gains, {_gain(e['edm'])}, ne dépasse pas {seuil} : le test peut trancher.</p>")
    # the power reached with no skill added (kappa = 0): the effect then measures the competitors' weakness in a world where
    # employment follows its trend, not the test's power; said whenever the file shows it
    sans = [esc(n) for k, n in T1P_NOMS.items() if k in e["par_concurrent"] and e["par_concurrent"][k]["puissance"]
            and e["par_concurrent"][k]["puissance"][0] >= e["puissance_visee"]]
    if sans:
        liste = sans[0] if len(sans) == 1 else ", ".join(sans[:-1]) + " et " + sans[-1]
        conclu += (f"<p>Sans aucune habileté ajoutée, le test réussit déjà dans au moins {pc(e['puissance_visee'])} des "
                   f"simulations contre ces concurrents : {liste}. Dans ces simulations, l'emploi suit sa tendance, et le module, qui "
                   "en tient compte, bat largement ces concurrents. Le gain minimal détectable mesure alors leur faiblesse dans ce "
                   "monde simulé, plus que la puissance du test.</p>")
    out = f"""<h3>Le test sur le passé (T1-p)</h3>
<p>Ce test se demande si le module de demande aurait bien prévu l'évolution de l'emploi des {nb(e['familles'])} familles
de métiers entre 2014-2015 et 2018-2019. Il n'utilise que les sources publiées en 2015. Tout a été fixé avant de lire l'emploi après
2015 : le document déposé le 8 décembre 2026 (version 5) gèle le module, ses quatre concurrents et la règle de succès.</p>
<p>Avant d'ouvrir les années suivantes, une simulation sur les années 2004 à 2015 a été faite ({nb(e['repetitions'])}
simulations, graine {e['graine']}). Elle mesure le plus petit gain que le test peut voir dans {pc(e['puissance_visee'])} des cas. C'est l'effet minimal
détectable :</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>
<th scope="col">Gain minimal détectable</th></tr></thead><tbody>{lignes}</tbody></table></div>
{conclu}"""
    r = _t1p_json("t1p-resultat.json")
    if not r:
        return out + "<p>L'emploi après 2015 n'est pas encore lu : le résultat du test sera publié ici.</p>"
    h4 = r["horizons"]["4"]
    v = r["verdict"]                    # written by scripts/t1_essai.py with robustesse_t1p.verdict (numpy stays off the site)
    if v not in ("réussi", "raté", "non concluant") or (e["non_concluant"] and v != "non concluant"):
        raise ValueError(f"T1-p: verdict {v!r} disagrees with the published minimum detectable effect")
    ordre = [k for k in T1P_NOMS if k in h4["concurrents"]]

    def liste(ks):
        n = [esc(T1P_NOMS[k]) for k in ks]
        return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " et " + n[-1]
    rows = "".join(
        f'<tr><th scope="row" data-label="Concurrent">{esc(T1P_NOMS[k])}</th>'
        f'<td data-label="Gain mesuré">{_gain(c["gain"])}</td>'
        f'<td data-label="Gain au pire (5 % des tirages)">{_gain(c["gain_p5"])}</td>'
        f'<td data-label="Ordre des métiers">{"pas moins bon" if c["rangs_ok"] else "pas prouvé"}</td></tr>'
        for k in ordre for c in [h4["concurrents"][k]])
    bat = [k for k in ordre if h4["concurrents"][k]["gain_ok"]]
    pas = [k for k in ordre if not h4["concurrents"][k]["gain_ok"]]
    phrases = []
    if bat:
        phrases.append(f"Le module prévoit mieux que {liste(bat)} : son gain reste positif dans au moins 95 % des tirages.")
    if pas:
        phrases.append(f"Contre {liste(pas)}, l'écart n'est pas sûr : le gain peut être nul ou négatif.")
    cal = []
    for nom, nominal in (("couverture_50", 0.5), ("couverture_80", 0.8)):
        x = h4[nom]
        sens = "" if not x["rejetee"] else (" : ses fourchettes sont trop larges" if x["part"] > nominal else
                                           " : ses fourchettes sont trop étroites")
        cal.append(f"{pct(x['part'])} des familles tombent dans sa fourchette à {pct(nominal)}{sens}")
    cal_txt = (f"<p>Justesse des fourchettes du module : {cal[0]} ; {cal[1]}. "
               + ("Elle n'est pas rejetée." if h4["calage_ok"] else "Elle est rejetée.") + "</p>")
    autres = []
    for h, titre in (("6", "Jusqu'en 2020-2021 (Covid)"), ("9", "Jusqu'en 2023-2024")):
        x = r["horizons"].get(h)
        if x:
            autres.append((titre, x))
    head = "".join(f'<th scope="col">{esc(t)}</th>' for t, _x in autres)
    sec = "".join(f'<tr><th scope="row" data-label="Concurrent">{esc(T1P_NOMS[k])}</th>'
                  + "".join(f'<td data-label="{esc(t)}">{_gain(x["concurrents"][k]["gain"])} '
                            f'(au pire {_gain(x["concurrents"][k]["gain_p5"])})</td>' for t, x in autres) + "</tr>"
                  for k in ordre)
    return out + f"""<p>Résultat : <strong>{esc(v)}</strong>. Sur la période principale, de 2014-2015 à 2018-2019, la règle de
succès est {"remplie" if r["regle_h4"] else "manquée"}.</p>
<p>{" ".join(phrases)}</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>
<th scope="col">Gain mesuré</th><th scope="col">Gain au pire (5 % des tirages)</th><th scope="col">Ordre des métiers</th></tr></thead>
<tbody>{rows}</tbody></table></div>
{cal_txt}
<p>Le gain compare l'erreur des prévisions, loi entière comprise (score CRPS). « Ordre des métiers » dit si le module classe les
familles au moins presque aussi bien que le concurrent.</p>
<details class="more-card"><summary>Les autres périodes, hors règle de succès</summary>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>{head}</tr></thead>
<tbody>{sec}</tbody></table></div></details>"""


# tests B and C with the BMO 2016-2026 (pre-registration v10): B exploratory, rolling origins 2016-2020; C confirmatory, forecasts
# frozen at the origin 2024; sentences follow the published files (scripts/t1r_edm.py, t1r_essai.py, t1r_previsions.py)
T1R_NOMS = {"tendance": "la tendance depuis 2004 prolongée", "metiers2022": "« Les métiers en 2022 » seul",
            "reference": "la formule publiée recalculée avec les sources de l'origine",
            "poids_egaux": "les trois sources à poids égaux"}
T1R_NOMS_C = {"tendance": "la tendance depuis 2004 prolongée", "metiers2030": "« Les métiers en 2030 » seul",
              "reference": "la formule publiée recalculée avec les sources de 2024",
              "poids_egaux": "les trois sources à poids égaux"}
T1R_LOTS = (("sans_2020", "Origines 2018 et 2019 (aucune période ne touche 2020)"), ("2016", "Origine 2016"),
            ("2017", "Origine 2017"), ("2018", "Origine 2018"), ("2019", "Origine 2019"), ("2020", "Origine 2020"))


def _t1r_table(lot: dict, ordre: list) -> str:
    rows = "".join(f'<tr><th scope="row" data-label="Concurrent">{esc(T1R_NOMS[k])}</th>'
                   f'<td data-label="Gain mesuré">{_gain(c["gain"])}</td>'
                   f'<td data-label="Gain au pire (5 % des tirages)">{_gain(c["gain_p5"])}</td>'
                   f'<td data-label="Ordre des métiers">{"pas moins bon" if c["rangs_ok"] else "pas prouvé"}</td></tr>'
                   for k in ordre for c in [lot["concurrents"][k]])
    return f"""<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>
<th scope="col">Gain mesuré</th><th scope="col">Gain au pire (5 % des tirages)</th><th scope="col">Ordre des métiers</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""


def t1r_html() -> str:
    out = """<h4>Les enquêtes BMO de 2016 à 2026 : deux tests de plus</h4>
<p>Les enquêtes « Besoins en main-d'œuvre » sont publiées chaque année depuis 2015. Le pré-enregistrement 10 les utilise pour deux
tests du même module.</p>
<p>Le <strong>test B</strong> refait la prévision depuis cinq origines, de 2016 à 2020, chacune avec la BMO de son année. Il est
<strong>exploratoire</strong> : l'emploi de 2004 à 2024 avait déjà été lu pour le test de 2015.</p>
<p>Le <strong>test C</strong> gèle aujourd'hui des prévisions faites depuis 2024, avec « Les métiers en 2030 » et la BMO 2024. Il
est <strong>confirmatoire</strong> : l'emploi qu'il prévoit n'est pas encore publié.</p>"""
    e = _t1p_json("edm-t1r-b.json")
    if not e:
        out += "<p>L'effet minimal détectable du test B est en cours de calcul : il sera publié ici avant le résultat.</p>"
    else:
        unknown = [k for k in e["par_concurrent"] if k not in T1R_NOMS]
        if unknown:
            raise ValueError(f"test B: competitor without a name: {unknown}")
        ordre = [k for k in T1R_NOMS if k in e["par_concurrent"]]
        lignes = "".join(f'<tr><th scope="row" data-label="Concurrent">{esc(T1R_NOMS[k])}</th>'
                         f'<td data-label="Gain minimal détectable">{_gain(e["par_concurrent"][k]["edm"])}</td></tr>'
                         for k in ordre)
        seuil = fr(100 * T1.SEUIL_NON_CONCLUANT, 0) + " %"
        if e["edm"] is None:
            conclu = (f"<p>Sur la grille prévue, le test ne réussit jamais dans {pc(e['puissance_visee'])} des simulations "
                      "contre tous les concurrents : il serait non concluant de toute façon.</p>")
        elif e["non_concluant"]:
            conclu = f"<p>Le plus grand de ces gains, {_gain(e['edm'])}, dépasse {seuil} : le test ne peut pas trancher.</p>"
        else:
            conclu = f"<p>Le plus grand de ces gains, {_gain(e['edm'])}, ne dépasse pas {seuil} : le test peut trancher.</p>"
        out += f"""<p>L'effet minimal détectable du test B, calculé avant de lire le résultat ({nb(e['repetitions'])} simulations,
graine {e['graine']}) :</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>
<th scope="col">Gain minimal détectable</th></tr></thead><tbody>{lignes}</tbody></table></div>
{conclu}"""
        r = _t1p_json("t1r-b-resultat.json")
        if not r:
            out += "<p>Le résultat du test B n'est pas encore calculé : il sera publié ici.</p>"
        else:
            v = r["verdict"]
            if v not in ("réussi", "raté", "non concluant") or (e["non_concluant"] and v != "non concluant"):
                raise ValueError(f"test B: verdict {v!r} disagrees with the published minimum detectable effect")
            ru = r["reunies"]
            out += f"""<p>Résultat du test B, les cinq origines réunies : <strong>{esc(v)}</strong> (exploratoire). La règle de
succès est {"remplie" if ru["regle"] else "manquée"}.</p>
{_t1r_table(ru, ordre)}
<p>Justesse des fourchettes du module : {pct(ru["couverture_50"]["part"])} des familles dans sa fourchette à 50 %,
{pct(ru["couverture_80"]["part"])} dans celle à 80 %. {"Elle n'est pas rejetée." if ru["calage_ok"] else "Elle est rejetée."}</p>
<details class="more-card"><summary>Chaque origine, et les origines sans 2020</summary>
<p>Ces calculs sont publiés à part, sans verdict. Les fenêtres des origines 2016, 2017 et 2020 touchent l'année 2020 (Covid).</p>
{"".join(f"<h5>{esc(t)}</h5>{_t1r_table(r[k], ordre)}" for k, t in T1R_LOTS if k in r)}</details>"""
    from . import robustesse_t1r_gel as T1R   # never robustesse_t1r here: it imports NumPy, which the site does not serve
    f = T1P_DIR / "t1r-c-previsions-2024.json"
    c = _t1p_json("t1r-c-previsions-2024.json")
    dg_c = None
    if c:
        import hashlib
        dg_c = hashlib.sha256(f.read_bytes()).hexdigest()
        if T1R.EMPREINTE_PREVISIONS_C and dg_c != T1R.EMPREINTE_PREVISIONS_C:
            raise ValueError("test C: the forecasts file differs from its frozen digest")
    elif T1R.EMPREINTE_PREVISIONS_C:
        # the file is not shipped with the site (bundle size): its frozen digest and summary are printed instead
        c = {"concurrents": T1R.PREVISIONS_C_RESUME["concurrents"], "familles": [None] * T1R.PREVISIONS_C_RESUME["familles"]}
        dg_c = T1R.EMPREINTE_PREVISIONS_C
    if not c:
        out += "<p>Les prévisions du test C ne sont pas encore gelées : elles seront publiées ici avec leur empreinte.</p>"
    else:
        unknown = [k for k in c["concurrents"] if k not in T1R_NOMS_C]
        if unknown:
            raise ValueError(f"test C: competitor without a name: {unknown}")
        conc = [esc(T1R_NOMS_C[k]) for k in c["concurrents"]]
        out += f"""<p>Les prévisions du test C sont gelées dans <code class="empreinte">docs/robustesse/t1r-c-previsions-2024.json</code>
(SHA-256 <code class="empreinte">{dg_c}</code>). Elles couvrent {nb(len(c["familles"]))} familles de
métiers, de 2023-2024 jusqu'à 2027-2028.</p>
<p>Elles seront comparées à l'emploi que publiera la Dares, année après année. Le résultat principal porte sur 2027-2028 ; les
années d'avant sont des points d'étape. Les concurrents : {", ".join(conc[:-1])} et {conc[-1]}.</p>
<p>Les mêmes prévisions sont aussi gelées avec la BMO 2025 et la BMO 2026. Elles servent de contrôle et n'entrent pas dans la
règle de succès.</p>"""
    return out


# test T4 (pre-registration v15): the short-term insertion model against the last published rate and the diploma-type mean; the
# sentences follow the files (scripts/t4_edm.py, t4_essai.py, t4_previsions.py); the 21 MB forecasts are printed by their digest only
T4_SOURCES = {"insersup": "Université et écoles (InserSup)", "inserjeunes": "BTS (InserJeunes)"}


def _t4_gain(g: dict) -> str:
    return f"{fr(100 * g['gain'], 1)} % (au moins {fr(100 * g['p5'], 1)} % dans 95 % des tirages)"


def _t4_cov(c: dict, nominal: int) -> str:
    verdict = "juste" if c["non_rejetee"] else ("trop large" if c["couverture"] > nominal / 100 else "trop étroite")
    return f"{pct(c['couverture'])} pour {nominal} % attendus : fourchette {verdict}"


# the version 1 chain (pre-registrations v16 and v17): every figure read from the files scripts/v16_chaine.py writes once, every
# sentence follows them; nothing a student reads uses it
V16_SOURCES = {"1": "sa propre ligne publiée", "2": "la loi prédictive de son type de diplôme",
               "3E": "des chiffres publiés enchaînés (niveau E)", "3D": "le chiffre national du Céreq corrigé (niveau D)"}


def _v16_classe(c: list[int]) -> str:
    return V16.CLASSES[c[0] - 1] if len(c) == 1 else f"entre « {V16.CLASSES[c[0] - 1]} » et « {V16.CLASSES[c[1] - 1]} »"


def v16_html() -> str:
    st = V16.stored()
    out = """<h3>Le nouveau calcul, version 1 : emploi stable et salaire (pré-enregistrements 16 à 26)</h3>
<p>Le cahier des charges commence par ce qui est observé : la part des sortants en emploi stable, et leur salaire. Les
pré-enregistrements 16 à 26 en fixent toutes les règles, avant tout calcul. Ce calcul reste en ombre : aucun élève ne le voit.</p>
<p>Le pré-enregistrement 17 corrige un point : 125 lignes d'InserSup portaient la même clé, une par site d'un même établissement.
Le site (UAI) entre donc dans la clé. Ce choix a été fait après avoir vu ces lignes, et il est déclaré comme tel.</p>
<p>Le pré-enregistrement 18 s'écarte du cahier des charges sur un point, par choix du propriétaire. InserSup ne publie pas le
salaire à 12 et 18 mois pour la promotion 2019. À ces deux horizons, le seuil et les frontières de salaire lisent donc les
promotions 2020 à 2022. Sans cela, les BUT n'auraient pas de classe. Ce choix a été fait après un essai à blanc, déclaré.</p>
<p>Le pré-enregistrement 19 corrige trois erreurs du code, trouvées par une relecture après le premier calcul. Les frontières ne
lisaient qu'une promotion par formation au lieu de trois. Un BTS en apprentissage prenait la loi des BTS de lycée au test T3. Et
l'empreinte des données lues était incomplète. Les règles ne changent pas : les frontières, les classes et le test T3 sont
refaits.</p>
<p>Le pré-enregistrement 20 ajoute la composition des admis au modèle du test T4, comme dans celui des classes. Le test sur le
passé ne change pas : aucune promotion qu'il lit n'a de composition connue. Les prévisions de 2025 sont gelées une seconde fois ;
les premières, faites sans elle, ne seront pas jugées.</p>
<p>Le pré-enregistrement 21 corrige la lecture des classes. Chaque formation prend la composition des admis de la promotion lue,
pas celle de la dernière. Son salaire ne compte comme publié qu'à cette promotion. Les classes et le test T3 sont refaits.</p>
<p>Le pré-enregistrement 22 complète la règle « toutes les formations classées ». Une formation sans chiffre à elle et sans type
couvert lit l'échelle de confiance : niveau E, puis D, puis C en dernier recours (confiance réduite). Une seule formation était
dans ce cas. La règle a été écrite après l'avoir vue, et c'est déclaré.</p>
<p>Le pré-enregistrement 23 corrige deux points trouvés en relecture. Un BTS dont le taux à 24 mois est extrapolé ne compte plus
comme publié. Les lois de remplacement du test T3 sont lues à l'horizon classé. Les classes et le test T3 sont refaits.</p>
<p>Le pré-enregistrement 24 corrige le salaire lu à 24 mois dans le test T3. Il garde son propre statut, publié ou non. Il n'est
jamais remplacé par celui de 30 mois. Les classes et le test T3 sont refaits.</p>
<p>Le pré-enregistrement 25 corrige le poids d'un master quand MonMaster ne donne pas ses admis : ses sortants de la promotion
classée, comme dans les profils. Les classes et le test T3 sont refaits.</p>
<p>Le pré-enregistrement 26 répond à l'échec du test T3, après avoir lu son diagnostic : le salaire faisait bouger les classes.
Quand le salaire d'une formation est retiré, sa loi de remplacement lit désormais sa discipline et sa région, si un test fixé à
l'avance le justifie.</p>
<p>Il calcule aussi un second classement, B, à côté du classement A du cahier des charges. Dans B, l'emploi stable suffit pour
atteindre une classe ; le salaire ne peut que la faire descendre, quand il est très bas. B s'écarte du cahier des charges, par choix
du propriétaire.</p>
<p>Les deux règles ont été choisies après avoir vu les résultats : le test T3 refait sur ces données est donc exploratoire. Seul un
test T3 sur de nouvelles données d'insertion, la graine 2028, peut ouvrir la porte : A d'abord, sinon B.</p>
<p>Les trois contrôles des lois a priori portent sur les modules de demande et d'offre. Le cahier des charges n'en écrit pas
encore les équations : ils seront calculés avec elles, avant toute estimation de ces modules.</p>"""
    pr = st["profils"]
    if not pr:
        return out + "<p>Les profils des cinq classes sont en cours de calcul : ils seront publiés ici, avec leur empreinte, avant tout classement.</p>"
    rows = []
    for h in ("12", "18", "24", "30"):
        p = pr["profils"].get(h)
        if not p:
            continue
        sal = " ; ".join(fr(x, 2) for x in p["salaire"]) if p.get("salaire") else "non calculé"
        rows.append(f'<tr><th scope="row" data-label="Horizon">{esc(h)} mois</th>'
                    f'<td data-label="Emploi stable (points)">{" ; ".join(fr(x, 1) for x in p["e1"])}</td>'
                    f'<td data-label="Salaire / seuil">{sal}</td><td data-label="Valeurs">{nb(p["valeurs"])}</td></tr>')
    b = pr["bts"]
    ps = pr.get("promotions_salaire") or {}
    court = sorted({tuple(v) for k, v in ps.items() if k in ("12", "18")})
    court_txt = (f" Pour le salaire à 12 et 18 mois : promotions {court[0][0]} à {court[0][-1]}." if len(court) == 1 else "")
    out += f"""<p>Les quatre frontières entre les cinq classes sont les 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles des promotions 2019 à 2021,
pondérés par les sortants.{court_txt} Elles sont gelées dans <code class="empreinte">{esc(V16.PROFILS_JSON)}</code> (SHA-256
<code class="empreinte">{esc(V16.EMPREINTE_PROFILS or "")}</code>).</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Horizon</th>
<th scope="col">Emploi stable (points)</th><th scope="col">Salaire / seuil</th><th scope="col">Valeurs</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p>Les BTS ont leur propre échelle, « emploi à 24 mois » : {" ; ".join(fr(x, 1) for x in b["e1"])} points, sur
{nb(b["valeurs"])} cellules. Elle ne se compare pas à celle des autres formations.</p>"""
    e = st["edm"]
    if not e:
        out += "<p>L'effet minimal détectable du test T4 de ce modèle est en cours de calcul : il sera publié avant le test.</p>"
    else:
        out += (f"<p>Test T4 de ce modèle : effet minimal détectable de {_gain(e['edm'])}, calculé avant le test. "
                + ("Le test ne peut donc pas trancher.</p>" if e["non_concluant"] else "Le test peut trancher.</p>"))
        r = st["resultat"]
        if r:
            v = r["verdict"]
            if v not in ("réussi", "raté", "non concluant") or (e["non_concluant"] and v != "non concluant"):
                raise ValueError(f"v16 T4: verdict {v!r} disagrees with the published minimum detectable effect")
            g = r["porte_t4"]
            lignes = "".join(f"<li>Promotion {esc(str(a['visees']['insersup']))}. Contre le dernier taux publié : "
                             f"{_t4_gain(a['C1'])}. Contre la moyenne du type : {_t4_gain(a['C2'])}.</li>" for a in r["annees"])
            out += f"""<p>Résultat sur le passé, exploratoire : <strong>{esc(v)}</strong>.</p><ul>{lignes}</ul>
<p>Pour la porte vers la version 2, le cahier des charges regarde la promotion {esc(str(g["promotion"]))} contre le dernier
taux publié. Le gain {"est" if g["reussie"] else "n'est pas"} positif dans au moins 95 % des tirages.</p>"""
            e1 = r.get("e1_base_30") or {}
            if e1.get("cellules"):
                out += (f"<p>L'emploi stable à 30 mois de la promotion {esc(str(e1['promotion']))}, sur "
                        f"{nb(e1['cellules'])} cellules : contre le dernier taux publié {_t4_gain(e1['C1'])}.</p>")
    if st["previsions"]:
        out += (f"<p>Les prévisions de la promotion 2025 par ce modèle sont gelées (SHA-256 "
                f"<code class=\"empreinte\">{esc(st['previsions']['empreinte'])}</code>). Elles seront jugées à sa publication.</p>")
    c = st["classes"]
    if not c:
        return out + "<p>Les classes de chaque formation sont en cours de calcul.</p>"
    k = c["comptes"]
    par = "".join(f"<li>{esc(V16_SOURCES.get(s_, s_))} : {nb(n)} formations.</li>" for s_, n in sorted(k["par_source"].items()))
    out += f"""<p>{nb(k["classees"])} formations sur {nb(k["formations"])} ont une classe, soit {pct(k["part_admis_classes"])}
des admis de la dernière campagne. {nb(k["seules"])} ont une classe seule ; les autres sont « entre » deux classes.
{nb(k["plafonnees"])} sont plafonnées à « {esc(V16.CLASSES[V16.CLASSE_PLAFOND - 1])} », faute de chiffre publié assez précis.</p>
<p>D'où vient le chiffre d'emploi :</p><ul>{par}</ul>"""
    ad = c.get("loi_salaire")
    if ad:
        out += (f"<p>Test d'adoption de la loi de remplacement du salaire : {nb(ad['cellules'])} cellules, laissées de côté par "
                f"établissement. L'erreur moyenne est de {fr(ad['erreur_type'], 3)} avec le type seul, de "
                f"{fr(ad['erreur_discipline_region'], 3)} avec la discipline et la région (logarithme du salaire). "
                + ("La loi avec la discipline et la région est donc adoptée.</p>" if ad["adoptee"]
                   else "La loi du type seul est donc gardée.</p>"))
    kb = c.get("comptes_B")
    if kb:
        out += (f"<p>Classement B : {nb(kb['seules'])} formations ont une classe seule, contre {nb(k['seules'])} dans le "
                f"classement A. Les autres sont « entre » deux classes.</p>")
    if k["sans_classe"]:
        fo = c.get("formations") or {}
        n_sc = len(k["sans_classe"])
        titre = "La formation sans classe" if n_sc == 1 else f"Les {nb(n_sc)} formations sans classe"
        items = [esc(x) + (f" ({esc(fo[x].get('fili') or '')} : {esc(fo[x].get('raison') or '')})" if x in fo else "")
                 for x in k["sans_classe"][:400]]
        out += f"<details class=\"more-card\"><summary>{titre}</summary><p>" + ", ".join(items) + "</p></details>"
    tf = st.get("t3_fautif")
    if tf:
        out += (f"<p>Un premier test T3, mesuré avec le code fautif, donnait {pct(tf['t3']['meme_classe'])} des formations dans "
                f"la même classe et {fr(100 * tf['t3']['deux_classes'], 2)} % à deux classes ou plus. Il est remplacé par la mesure "
                f"ci-dessous (SHA-256 <code class=\"empreinte\">{esc(V16.EMPREINTE_T3_FAUTIF)}</code>).</p>")
    t = c["t3"]
    expl = t.get("statut") == "exploratoire"
    out += t3_v26_html(t, "exploratoire" if expl else "")
    tc = c.get("t3_confirmatoire")
    if tc:
        out += t3_v26_html(tc, "confirmatoire")
    t46 = st.get("t3_v46")
    if t46:
        out += t3_lecture_html(t46, "exploratoire")
    p50 = st.get("porte_v50")
    if p50:
        p61 = st.get("porte_v61")
        return out + porte_v50_html(p50) + (porte_v61_html(p61) if p61 else "") + projection_html()
    pt = c["porte"]
    if "classement" in pt:
        t3_txt = ("T3 confirmatoire réussi par le classement " + pt["classement"] if pt["classement"]
                  else ("T3 confirmatoire raté par les deux classements" if pt["t3_statut"] == "confirmatoire"
                        else "le T3 confirmatoire attend de nouvelles données d'insertion"))
    else:
        t3_txt = "T3 est " + ("réussi" if pt["t3_ok"] else "raté")
    ecart = (" Le classement B s'écarte du cahier des charges, par choix du propriétaire."
             if pt.get("classement") == "B" else "")
    out += f"""<p>La porte vers la version 2 demande trois conditions. La couverture est de {pct(pt["couverture"] or 0)}
({pct(V16.PORTE_COUVERTURE)} demandés) ; T4 sur la promotion 2023 est {"réussi" if pt["t4_ok"] else "raté ou pas encore calculé"} ;
{t3_txt}. La porte est <strong>{"franchie" if pt["franchie"] else "fermée"}</strong> :
{"la couche 2035 peut être construite." if pt["franchie"] else "le calcul reste sur ce qui est observé."}{ecart}</p>"""
    return out


def t3_v26_html(t: dict, statut: str) -> str:
    """One T3 result (v16 7, v26 3): classement A, then B when measured, the status said."""
    def ligne(nom: str, x: dict) -> str:
        return (f"<li>Classement {nom} : {pct(x['meme_classe'])} des formations gardent leur classe ({pct(V16.T3_MEME)} "
                f"demandés) ; {fr(100 * x['deux_classes'], 1)} % changent de deux classes ou plus ({pct(V16.T3_DEUX)} au plus). "
                f"Le test est <strong>{'réussi' if x['reussi'] else 'raté'}</strong>.</li>")
    titre = f"Test de stabilité T3 {statut}".strip()
    out = f"<p>{titre}, sur {nb(t['perturbations'])} perturbations (graine {t['graine']}) :</p><ul>" + ligne("A", t)
    if t.get("B"):
        out += ligne("B", t["B"])
    out += "</ul>"
    if t.get("B"):
        out += "<p>La perturbation des poids ne change pas le classement B, qui n'a pas de poids.</p>"
    if statut == "exploratoire":
        out += "<p>Ce test est exploratoire : il ne peut pas ouvrir la porte.</p>"
    return out


def porte_v50_html(p: dict) -> str:
    """Pre-registration v50: today's public data, the T3 of the day per classement, the open gate and the confidence indices."""
    t, pt = p["t3"], p["porte"]
    fin = max(max(v) for v in p["fenetres"]["e1"].values())

    def ligne(nom: str, x: dict) -> str:
        return (f"<li>Classement {nom} : pour {pct(x['stables'])} des formations, la classe perturbée reste dans ce qui est "
                f"affiché ({pct(V16.T3_MEME)} pour réussir). Pour {fr(100 * x['deux_classes'], 2)} %, elle s'en éloigne de deux "
                f"classes ou plus ({pct(V16.T3_DEUX)} au plus). Règle du pré-enregistrement 46 : "
                f"<strong>{'réussie' if x['reussi'] else 'ratée'}</strong>.</li>")
    ens = V16.CONF_ENSEMBLE_V50
    fo = V16.CONF_FORMATION_V50
    rep = p["confiance_formations"]
    out = f"""<h4>La porte jugée avec les données d'aujourd'hui (pré-enregistrement 50)</h4>
<p>Le propriétaire a demandé que la robustesse se calcule avec les seules données publiques disponibles aujourd'hui. Les repères
des classes lisent donc toutes les promotions publiées depuis {V16.PROMO_MIN_V50}, jusqu'à {fin}. Le seuil de salaire ne change pas.</p>
<p>Test de stabilité du jour, sur {nb(t['perturbations'])} perturbations (graine {t['graine']}). Il est
<strong>mesuré sur des données déjà vues</strong> : elles avaient servi à construire le classement.</p><ul>{ligne("A", t["lecture"])}{ligne("B", t["B"]["lecture"])}</ul>"""
    if pt["franchie"]:
        retenu = ("le classement A, qui réussit la règle" if pt["classement"] == "A"
                  else "le classement B, car le classement A ne réussit pas la règle")
        out += f"""<p>La porte vers la version 2 est <strong>ouverte</strong>. La couverture est de {pct(pt["couverture"] or 0)}
({pct(V16.PORTE_COUVERTURE)} demandés) et le test de prévision T4 est réussi. Le test de stabilité ne ferme plus la porte : c'est
un choix du propriétaire, qui s'écarte du cahier des charges. Il fixe un indice de confiance. Classement retenu : {retenu}.</p>
<p>Indice de confiance d'ensemble : <strong>{esc(pt["confiance"])}</strong>. Il est « élevée » si la règle est réussie. Il est
« moyenne » à partir de {pct(ens[1][0])} de formations stables et {fr(100 * ens[1][1], 0)} % au plus à deux classes d'écart, « faible » sinon.</p>
<p>Indice de chaque formation, selon la part des perturbations où sa classe reste dans ce qui est affiché : « élevée » à partir de
{pct(fo[0][0])}, « moyenne » à partir de {pct(fo[1][0])}, « faible » sinon. Il ne dépasse jamais l'indice d'ensemble. Élevée :
{nb(rep.get("élevée", 0))} formations ; moyenne : {nb(rep.get("moyenne", 0))} ; faible : {nb(rep.get("faible", 0))}.</p>"""
    else:
        out += f"""<p>La porte vers la version 2 reste <strong>fermée</strong> : la couverture ({pct(pt["couverture"] or 0)}) ou le test
de prévision T4 ne suffit pas. Le calcul reste sur ce qui est observé.</p>"""
    out += ("<p>Les données publiées plus tard (insertion 2025, emploi de la Dares, Céreq, LIFT) serviront de contrôles. "
            "Un contrôle raté abaisse la confiance d'un niveau.</p>")
    return out


def porte_v61_html(p: dict) -> str:
    """Pre-registration v61: no drawn salary, the salary's veto only when published, the business-school bachelors read also
    « sous condition de poursuite d'études », the T3 of the day again (seed 2030), with the counts v61 section 5 publishes."""
    t, pt = p["t3"], p["porte"]
    nv, ec, og, ch = p["non_voisines"], p["ecoles_commerce"], p["origine_salaire"], p["changements"]
    rep = p["confiance_formations"]

    def ligne(nom: str, x: dict) -> str:
        return (f"<li>Classement {nom} : {pct(x['stables'])} des formations restent dans ce qui est affiché ({pct(V16.T3_MEME)} "
                f"pour réussir). {fr(100 * x['deux_classes'], 2)} % s'en éloignent de deux classes ou plus "
                f"({pct(V16.T3_DEUX)} au plus). Règle : <strong>{'réussie' if x['reussi'] else 'ratée'}</strong>.</li>")
    retenu = "A" if pt["classement"] == "A" else "B"
    lec = ec.get("lecture") or {}
    seconde = p.get("t3_seconde_lecture")
    out = f"""<h4>Deux défauts corrigés (pré-enregistrement 61)</h4>
<p>Une formation sans salaire publié recevait un salaire tiré au hasard. Ce hasard pouvait la classer « entre 1 et 3 ». Désormais,
le salaire vient de la formation elle-même ou de formations proches (même diplôme, même niveau). Sinon, la formation est classée
sur l'emploi stable seul. Seul un salaire publié peut faire tomber une formation de classe.</p>
<p>Origine du salaire des formations classées : publié pour {nb(og.get("publié", 0))}. Lu par le modèle, sur la formation ou
sur des formations proches, pour {nb(og.get("formations proches", 0))}. Aucun pour {nb(og.get("aucun", 0))}.</p>
<p>Formations lues entre deux classes qui ne se touchent pas, classement B : {nb(nv["v50_B"])} avant, {nb(nv["v61_B"])} après.
Classement A : {nb(nv["v50_A"])} avant, {nb(nv["v61_A"])} après.</p>
<p>Un bachelor d'école de commerce est aussi lu <strong>sous condition de poursuite d'études</strong>. Il est lu sur le programme
bac + 5 de son école ({nb(lec.get("ecole_bac5", 0))} formations). Sinon, il est lu sur les diplômes bac + 5 grade master de
France ({nb(lec.get("national_bac5", 0))}). Quand le bachelor a ses propres chiffres, les deux lectures sont publiées côte à côte
({nb(ec["deux_lectures"])} formations). On ne les compare jamais comme un même diplôme.</p>
<p>Changements de lecture dus aux deux règles, classement B : {nb(ch["regles_B"])}. Dus au fichier InserSup republié le
17 décembre : {nb(ch["fichier_B"])}.</p>
<p>Test de stabilité refait une fois, sur {nb(t['perturbations'])} perturbations (graine {t['graine']}). Il est mesuré sur
des données déjà vues.</p><ul>{ligne("A", t["lecture"])}{ligne("B", t["B"]["lecture"])}</ul>"""
    if seconde:
        out += (f"<p>Seconde lecture des bachelors, classement B : {pct(seconde['B']['lecture']['stables'])} restent dans ce qui "
                f"est affiché.</p>")
    out += f"""<p>La porte reste <strong>{'ouverte' if pt['franchie'] else 'fermée'}</strong>. Classement retenu : {retenu}.
Indice de confiance d'ensemble : <strong>{esc(pt["confiance"])}</strong>. Élevée : {nb(rep.get("élevée", 0))} formations ;
moyenne : {nb(rep.get("moyenne", 0))} ; faible : {nb(rep.get("faible", 0))}.</p>
<p>Un premier calcul avait un défaut de code : le classement B restait plafonné par l'incertitude d'un salaire non publié. Il
reste publié à part (SHA-256 <code class="empreinte">{esc(V16.EMPREINTE_PORTE_V61_FAUTIF)}</code>). Un second défaut gardait,
dans le test de stabilité, un salaire publié retiré sans loi pour le remplacer : aucune formation n'était concernée. Ce deuxième
calcul lisait aussi sur la moyenne nationale 21 bachelors dont l'école publie un bac + 5 grade master. Il reste publié à part
(SHA-256 <code class="empreinte">{esc(V16.EMPREINTE_PORTE_V61_FAUTIF2)}</code>).</p>
<p>Le résultat du pré-enregistrement 50 reste publié (SHA-256 <code class="empreinte">{esc(V16.EMPREINTE_PORTE_V50)}</code>).
Celui-ci a pour empreinte <code class="empreinte">{esc(V16.EMPREINTE_PORTE_V61 or "")}</code>.</p>"""
    return out


GROUPES_NOMS = {"technologie": "technologie (IA)", "macro": "économie", "demographie": "démographie",
                "comportement": "choix des candidats", "mesure": "mesure", "structure": "répartition entre métiers"}
VARIANTES_NOMS = {"reference_2000": "Référence (2 000 premiers tirages)", "t_m_2026": "Adoption rapide de l'IA (milieu en 2026)",
                  "concentration_2": "Répartition entre métiers plus incertaine (concentration 2)",
                  "concentration_20": "Répartition entre métiers moins incertaine (concentration 20)",
                  "sigma_0.1": "Effet de la classe sur les candidatures, σ = 0,1",
                  "sigma_0.2": "Effet de la classe sur les candidatures, σ = 0,2",
                  "sigma_0.3": "Effet de la classe sur les candidatures, σ = 0,3"}


def projection_html(pj: dict | None = None, empreintes: tuple | None = None) -> str:
    """Pre-registration v51: the 2035 projection of the job families and of the formations, method page only. The digests
    printed are those of the files shown (v55 2, Codex): `PJ.affichee()` gives both."""
    if pj is None:
        pj, e_fam, e_form = PJ.affichee()
    else:
        e_fam, e_form = empreintes or (None, None)
    if not pj:
        return ""
    vn = int(str(pj.get("version") or "rm0")[2:] or 0)
    v55, v56, v57 = vn >= 55, vn >= 56, vn >= 58
    fams, fo, ctrl = pj["familles"], pj["formations"], pj["controles"]
    li = pj.get("liens_v54")
    noms = {c: v["famille"] for c, v in RBA.familles().items()}
    rep = pj.get("confiance_formations") or {}
    lift = pj["controle_lift"]["moyennes"]
    ans = sorted(lift)
    out = f"""<h4>La projection 2035 (pré-enregistrements 51 à {vn if v55 else "54" if li else "53"})</h4>
<p>La porte étant ouverte, la projection a été calculée sur {nb(pj["tirages"])} tirages (graine {pj["graine"]}).
Elle n'est montrée que sur cette page : rien ne change pour les élèves.</p>
<p>Un premier calcul donnait encore des candidats à des masters absents de la dernière session MonMaster. Il est gardé à part
(SHA-256 <code class="empreinte">{esc(PJ.EMPREINTE_PROJECTION_V51_FAUTIF)}</code>). Le calcul a été refait une fois
(pré-enregistrements 52 et 53) : seuls le stock, la tension et les sortants des masters concernés pouvaient changer.</p>"""
    if li:
        st = li.get("statuts") or {}
        sans = st.get("a_reprendre", 0) + st.get("sans_lien", 0) + st.get("aucune_cible", 0)
        out += f"""<p>Le pré-enregistrement 54 ajoute les liens vérifiés par le propriétaire du site. {nb(li["nouvelles"])} formations
qui n'avaient aucun lien en reçoivent un. Les formations déjà reliées gardent exactement leurs tirages.</p>
<p>{nb(li["dn_made"])} DN MADE rangés avec les BPJEPS prennent leur vrai type. {nb(li["sans_sortie"])} années préparatoires et
diplômes d'établissement n'ont plus de sortants : leurs élèves poursuivent leurs études.</p>
<p>{nb(sans)} formations restent sans lien, à reprendre. Le calcul de la version 53 reste publié (SHA-256
<code class="empreinte">{esc(PJ.EMPREINTE_PROJECTION)}</code>) ; celui-ci le remplace comme référence.</p>
"""
    if v55:
        out += f"""<p>Le pré-enregistrement 55 corrige le type écrit pour chaque formation : c'est maintenant le type de diplôme
(DCG, diplôme d'État paramédical, DN MADE…), et non plus la filière Parcoursup. Rien d'autre ne change. Le calcul de la
version 54 reste publié (SHA-256 <code class="empreinte">{esc(PJ.EMPREINTE_PROJECTION_V54)}</code>).</p>
"""
    l6 = pj.get("liens_v56") if v56 else None
    if l6:
        st6, cf6 = l6.get("statuts") or {}, l6.get("confiance") or {}
        out += f"""<p>Le pré-enregistrement 56 lit les liens repris par le propriétaire du site pour les formations restées sans
lien. {nb(l6["nouvelles"])} formations en reçoivent un ; les formations déjà reliées gardent exactement leurs tirages.</p>
<p>Chaque formation ne garde que les familles de métiers du niveau de son diplôme (cadres pour un Bac + 5, par exemple).
{nb(l6["replis_niveau"])} codes métiers n'ont aucune famille à ce niveau : ils gardent toutes les leurs.
{nb(l6["codes_sans_famille"])} codes ne mènent qu'à des familles hors du modèle. {nb(st6.get("aucune_famille", 0))}
{"formation reste" if st6.get("aucune_famille", 0) <= 1 else "formations restent"} ainsi sans lien.</p>
<p>{nb(l6["sans_sortie"])} formations n'ont plus de sortants : leurs élèves poursuivent dans une formation déjà comptée
(mise à niveau en hôtellerie-restauration, préparations), pour ne pas les compter deux fois.</p>
<p>Confiance donnée par le propriétaire : haute {nb(cf6.get("haute", 0))}, moyenne {nb(cf6.get("moyenne", 0))}, non dite
{nb(cf6.get("non dite", 0))}. Elle est comptée, jamais utilisée comme un poids.</p>"""
        av = re.findall(r"\b(\d{1,4})\b", re.sub(r"\([^)]*\)", "", str(l6.get("a_verifier") or "").split("À reprendre", 1)[-1]))
        if av:
            out += f"""<p>Lignes de la feuille « À reprendre » que le propriétaire signale à vérifier : {esc(", ".join(av))}.</p>"""
        out += f"""<p>Le calcul de la version 55 reste publié (SHA-256
<code class="empreinte">{esc(PJ.EMPREINTE_PROJECTION_V55)}</code>).</p>
"""
    e7 = pj.get("emprunts_v57") if v57 else None
    if e7:
        r7 = e7.get("par_regle") or {}
        out += f"""<p>Les pré-enregistrements 57 et 58 donnent une perspective à ces {nb(e7["formations"])} formations sans sortants. C'est
celle de la formation où vont leurs élèves : on la dit « empruntée », avec une confiance faible.</p>
<ul><li>{nb(r7.get("mise_a_niveau_bts_mhr", 0))} mises à niveau en hôtellerie-restauration prennent celle du BTS
« Management en hôtellerie restauration » du même établissement.</li>
<li>{nb(r7.get("cupge_licence", 0))} cycle préparatoire universitaire prend la moyenne des licences d'informatique et de
mathématiques de son université.</li>
<li>{nb(r7.get("pppe_professeur_ecoles", 0))} préparations au professorat prennent celle de la famille des enseignants.</li></ul>
<p>Leurs élèves ne sont toujours comptés qu'une fois, à la sortie de la formation suivante. Rien d'autre ne change. Le calcul de
la version 56 reste publié (SHA-256 <code class="empreinte">{esc(PJ.EMPREINTE_PROJECTION_V56)}</code>).</p>
"""
    out += f"""<p>Indice de confiance : <strong>{esc(pj["porte"]["confiance"])}</strong>, celui du pré-enregistrement 50. Il est
<strong>mesuré sur des données déjà vues</strong>. Formations : élevée {nb(rep.get("élevée", 0))} ; moyenne
{nb(rep.get("moyenne", 0))} ; faible {nb(rep.get("faible", 0))}.</p>
<p>Le centre de la projection suit la croissance publiée de « Les métiers en 2030 », entre ses scénarios. L'IA n'y ajoute que de
l'incertitude : son effet réel n'est pas encore mesuré.</p>
<ul><li>Contrôles préalables refaits avec les valeurs de la version 39 : ils retrouvent exactement le résultat publié.</li>
<li>Les mêmes contrôles avec l'emploi du pont de la version 47 : <strong>{"réussis" if ctrl["reussis"] else "ratés"}</strong>.</li>
<li>Le stock de chaque famille reste stable (rayon spectral sous 1) dans {pct(pj["rayon_spectral"]["part_sous_1"])} des tirages
({pct(pj["rayon_spectral"]["seuil"])} demandés).</li>
<li>Part des offres d'emploi qui citent l'IA générative (LIFT) : """ + " ; ".join(
        f"{fr(100 * lift[a]['moyenne'], 3)} % en {a}" for a in ans if lift[a]["moyenne"] is not None) + (
        f". Elle {'monte' if pj['controle_lift']['monte'] else 'ne monte pas'} chaque année, comme le suppose la courbe "
        "d'adoption.</li></ul>")
    out += """<p>E2 est la part des tirages où l'emploi baisse de plus de 10 % entre 2030 et 2035. Ces parts ne sont ni le
risque d'une personne, ni une chance d'emploi : elles ne disent rien du parcours d'un élève.</p>"""
    lignes = []
    for c in sorted(fams, key=lambda k: (-fams[k]["E2"], k)):
        f = fams[c]
        e5, _, e50, _, e95 = f["emploi"][-1]
        t50 = f["niveau_tension"][-1][2]
        g3 = ", ".join(GROUPES_NOMS.get(g, g) for g in (f["sobol"]["trois_groupes"] or [])) or "non défini"
        lignes.append(f"<tr><td>{esc(noms.get(c, c))}</td><td>{nb(round(e50))} ({nb(round(e5))} à {nb(round(e95))})</td>"
                      f"<td>{pct(f['E2'])}</td><td>{fr(t50, 2)}</td><td>{esc(g3)}</td></tr>")
    out += ("<details class=\"more-card\"><summary>Les " + nb(len(fams)) + " familles de métiers en 2035</summary>"
            "<div class=\"table-wrap\"><table><thead><tr><th>Famille</th><th>Emploi en 2035 : médiane (5 % à 95 % des tirages)"
            "</th><th>E2</th><th>Tension en 2035 (médiane)</th><th>Ce qui pèse le plus</th></tr></thead><tbody>"
            + "".join(lignes) + "</tbody></table></div></details>")
    q = fo["variation_mediane_centiles"]
    e2q = fo["E2_centiles"]
    out += f"""<p>{nb(fo["reliees"])} formations sur {nb(fo["formations"])} sont reliées à des métiers. Leur perspective est la
variation moyenne de l'emploi des métiers visés de 2030 à 2035, pondérée par la répartition des sortants entre familles.</p>
<p>Pour la moitié des formations reliées, cette variation médiane est entre {fr(100 * q[1], 1)} % et {fr(100 * q[3], 1)} %.
Pour 95 % d'entre elles, E2 est sous {pct(e2q[4])}.</p>
<p>{nb(fo["dependantes"])} formations dépendent surtout de la méthode : leur résultat tient d'abord à la répartition de leurs
sortants entre métiers.</p>"""
    sp = fo.get("sortants_par_type") or {}
    rows = "".join(
        f"<tr><td>{esc(PJ_TYPES.get(t, t))}</td><td>{nb(v['n'])}</td><td>{nb(v['sans_lien'])}</td><td>"
        f"{pct(sp[t]['part_sortants_sans_lien']) if t in sp and sp[t].get('part_sortants_sans_lien') is not None else '—'}</td></tr>"
        for t, v in sorted(fo["par_type"].items()))
    out += ("<details class=\"more-card\"><summary>Les formations sans lien vers des métiers, par type</summary>"
            "<div class=\"table-wrap\"><table><thead><tr><th>Type</th><th>Formations</th><th>Sans lien</th>"
            "<th>Part des sortants sans lien</th></tr></thead><tbody>" + rows + "</tbody></table></div>"
            "<p>Une formation sans lien n'a pas de perspective. Un lien nouveau passera par un pré-enregistrement à part.</p></details>")
    sens = pj["sensibilites"]
    srows = "".join(
        f"<tr><td>{esc(VARIANTES_NOMS.get(k, k))}</td>"
        f"<td>{pct(sum(f['E2'] for f in v['familles'].values()) / max(1, len(v['familles'])))}</td>"
        f"<td>{fr(100 * v['formations']['variation_mediane_centiles'][2], 1)} %</td>"
        f"<td>{pct(v['formations']['E2_centiles'][4])}</td></tr>"
        for k, v in sorted(sens.items(), key=lambda kv: list(VARIANTES_NOMS).index(kv[0]) if kv[0] in VARIANTES_NOMS else 99))
    out += ("<details class=\"more-card\"><summary>Les sensibilités, à côté de la référence</summary>"
            "<p>Chacune reprend les 2 000 premiers tirages et ne change qu'un paramètre. Aucune ne remplace la référence.</p>"
            "<div class=\"table-wrap\"><table><thead><tr><th>Variante</th><th>E2 moyen des familles</th>"
            "<th>Variation médiane des formations</th><th>E2 des formations (95e centile)</th></tr></thead><tbody>"
            + srows + "</tbody></table></div>")
    ref = sens.get("reference_2000", {}).get("familles", {})
    sig = [k for k in sens if k.startswith("sigma_")]
    if ref and sig:
        ecart = max(abs(sens[k]["familles"][c]["stock_2035_median"] - ref[c]["stock_2035_median"]) / ref[c]["stock_2035_median"]
                    for k in sig for c in ref if ref[c]["stock_2035_median"])
        out += (f"<p>L'effet de la classe ne joue que sur les candidats, donc sur le stock et la tension, jamais sur l'emploi. Il "
                f"déplace le stock médian de 2035 d'au plus {fr(100 * ecart, 2)} %.</p>")
    out += "</details>"
    so = pj["sobol"]
    premiers: dict = {}
    for f in fams.values():
        g = (f["sobol"]["trois_groupes"] or [None])[0]
        if g:
            premiers[g] = premiers.get(g, 0) + 1
    out += (f"<p>Indices de Sobol sur {nb(so['points'])} points ({nb(so['evaluations'])} évaluations). Le groupe qui pèse le plus "
            "pour l'emploi d'une famille : " + " ; ".join(
                f"{esc(GROUPES_NOMS.get(g, g))} pour {nb(n)} familles" for g, n in sorted(premiers.items(), key=lambda x: -x[1]))
            + ".</p>")
    out += """<p>Le classement de la version 2 et la variante de Shapley ne sont pas calculés ici. L'incertitude des tables de
passage entre nomenclatures et l'erreur de sondage de l'emploi ne sont pas propagées. La dérive bornée et les indices de Sobol de
E2 ne sont pas calculés non plus.</p>"""
    if e_fam and e_form:
        out += (f"<p>Fichier des familles : SHA-256 <code class=\"empreinte\">{esc(e_fam)}</code>. Fichier par "
                f"formation, non servi par le site : SHA-256 <code class=\"empreinte\">{esc(e_form)}"
                "</code>.</p>")
    return out


def t3_lecture_html(t: dict, statut: str) -> str:
    """v46 part 1: T3 judged on the reading shown to the student (one class, or « Entre X et Y »), classements A and B."""
    def ligne(nom: str, x: dict) -> str:
        return (f"<li>Classement {nom} : pour {pct(x['stables'])} des formations, la classe la plus probable reste dans ce qui "
                f"est affiché ({pct(V16.T3_MEME)} demandés). Pour {fr(100 * x['deux_classes'], 1)} %, elle s'en éloigne de "
                f"deux classes ou plus ({pct(V16.T3_DEUX)} au plus). Le test est "
                f"<strong>{'réussi' if x['reussi'] else 'raté'}</strong>.</li>")
    lb = (t.get("B") or {}).get("lecture")
    out = (f"<p>Le même test jugé sur ce que lit l'élève (pré-enregistrement 46), {statut}. On affiche une classe seule quand elle "
           f"est assez sûre, sinon « Entre X et Y ». Classe seule affichée pour {pct(t['lecture']['classe_seule'])} des "
           f"formations dans le classement A.</p><ul>" + ligne("A", t["lecture"]) + (ligne("B", lb) if lb else "") + "</ul>")
    if statut == "exploratoire":
        out += "<p>Ce test a été écrit après avoir vu les résultats : il ne peut pas ouvrir la porte.</p>"
    return out


def t4_html() -> str:
    st = T4.stored()
    out = """<h4>Prévoir l'insertion de la promotion suivante : le test T4</h4>
<p>Le cahier des charges demande un modèle qui prévoit le taux d'emploi des sortants de chaque formation, à 6, 12 et 18 mois.
Le pré-enregistrement 15 le compare à deux concurrents simples.</p>
<ul><li>Le <strong>dernier taux publié</strong> de la formation : c'est le plus difficile à battre.</li>
<li>La <strong>moyenne du type de diplôme</strong>.</li></ul>
<p>Le modèle tient compte de la formation, de sa discipline, de son établissement, de sa région et des écarts d'une année à
l'autre. Il ne connaît ni les tensions du marché du travail ni le profil des admis.</p>"""
    e = st["edm"]
    if not e:
        return out + "<p>L'effet minimal détectable du test est en cours de calcul : il sera publié ici avant le résultat.</p>"
    seuil = fr(100 * T4.EDM_MAX, 0) + " %"
    out += f"""<p>Effet minimal détectable, calculé avant le test sur la promotion 2022 : {_gain(e['edm'])}. Il ne dépasse
{"pas " if not e["non_concluant"] else ""}{seuil} : le test {"peut" if not e["non_concluant"] else "ne peut pas"} trancher.</p>"""
    r = st["resultat"]
    if not r:
        out += "<p>Le résultat du test sur le passé n'est pas encore calculé : il sera publié ici.</p>"
    else:
        v = r["verdict"]
        if v not in ("réussi", "raté", "non concluant") or (e["non_concluant"] and v != "non concluant"):
            raise ValueError(f"T4: verdict {v!r} disagrees with the published minimum detectable effect")
        ok = all(a["reussie"] for a in r["annees"])
        if (v == "réussi") != (ok and not e["non_concluant"]):
            raise ValueError("T4: verdict disagrees with the years")
        rows = []
        for a in r["annees"]:
            vis = esc(str(a["visees"]["insersup"]))
            rows.append(f'<tr><th scope="row" data-label="Promotion prévue">{vis}</th>'
                        f'<td data-label="Contre le dernier taux publié">{_t4_gain(a["C1"])}</td>'
                        f'<td data-label="Contre la moyenne du type">{_t4_gain(a["C2"])}</td>'
                        f'<td data-label="Année réussie">{"oui" if a["reussie"] else "non"}</td></tr>')
        out += f"""<p>Le test sur le passé prévoit la promotion 2023 avec les promotions 2019 à 2022, puis la promotion 2024 avec 2019 à
2023. Il est <strong>exploratoire</strong> : ces promotions avaient déjà été lues pour le socle.</p>
<p>Résultat : <strong>{esc(v)}</strong>. Il faut battre les deux concurrents deux années de suite, sans doute possible.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Promotion prévue</th>
<th scope="col">Contre le dernier taux publié</th><th scope="col">Contre la moyenne du type</th><th scope="col">Année réussie</th>
</tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<p>Un gain positif veut dire que le modèle se trompe moins que le concurrent, mesuré par le score CRPS.</p>"""
        det = []
        for a in r["annees"]:
            for src, nom in T4_SOURCES.items():
                d = a["detail"].get(src)
                if d:
                    det.append(f'<tr><th scope="row" data-label="Promotion">{esc(str(a["visees"][src]))}</th>'
                               f'<td data-label="Source">{esc(nom)}</td><td data-label="Cellules">{nb(d["cellules"])}</td>'
                               f'<td data-label="Contre le dernier taux">{fr(100 * d["gain_C1"], 1)} %</td>'
                               f'<td data-label="Contre la moyenne du type">{fr(100 * d["gain_C2"], 1)} %</td></tr>')
        cal = "".join(f"<li>Promotion {esc(str(a['visees']['insersup']))} : {_t4_cov(a['in50'], 50)} ; "
                      f"{_t4_cov(a['in80'], 80)}.</li>" for a in r["annees"])
        rg = [a["rangs"] for a in r["annees"] if a["rangs"].get("calcule")]
        rangs = "".join(f"<li>Promotion {esc(str(a['visees']['insersup']))}, {nb(a['rangs']['cellules'])} cellules : le modèle "
                        f"{fr(a['rangs']['spearman_modele'], 2)}, le modèle publié {fr(a['rangs']['spearman_reference'], 2)}.</li>"
                        for a in r["annees"] if a["rangs"].get("calcule"))
        out += f"""<details class="more-card"><summary>Le détail par source, les fourchettes et l'ordre des formations</summary>
<p>Par source, sans verdict. Les cumuls de BTS se recouvrent : deux cumuls successifs partagent une année de sortants, ce qui aide
le dernier taux publié.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Promotion</th><th scope="col">Source</th>
<th scope="col">Cellules</th><th scope="col">Contre le dernier taux</th><th scope="col">Contre la moyenne du type</th></tr></thead>
<tbody>{"".join(det)}</tbody></table></div>
<p>Un écart au texte, trouvé après coup : pour les BTS de lycée, le texte lit la discipline aux chiffres 4 à 6 du code de
formation. Le groupe NSF y est aux chiffres 7 à 9. Le modèle a suivi le texte.</p>
<p>Justesse des fourchettes du modèle :</p><ul>{cal}</ul>
{"<p>Ordre des formations, corrélation de rang avec le taux réalisé, sur les formations reliées au modèle publié :</p><ul>" + rangs + "</ul>" if rg else "<p>Trop peu de formations sont reliées au modèle publié pour comparer l'ordre.</p>"}
</details>"""
    pv = st["previsions"]
    if not pv:
        out += "<p>Les prévisions de la promotion suivante ne sont pas encore gelées : elles seront publiées ici avec leur empreinte.</p>"
    else:
        out += f"""<p>Le test qui compte est confirmatoire. Les prévisions de la promotion {esc(str(pv["visees"]["insersup"]))} sont
gelées dans <code class="empreinte">{esc(T4.PREVISIONS_JSON)}</code> (SHA-256 <code class="empreinte">{esc(pv["empreinte"])}</code>).</p>
<p>Elles seront jugées quand le ministère publiera cette promotion, avec les mêmes règles.</p>"""
    return out


# backtest at the origin 2012 (pre-registration v8 section 4, v9), EXPLORATORY: the published effect, then the test and the
# pooled 2012 + 2015 bootstrap; sentences follow the files (scripts/t1o_edm.py, scripts/t1o_essai.py), numpy stays off the site
T1O_NOMS = {"tendance": "la tendance depuis 2004 prolongée", "metiers2020": "« Les métiers en 2020 » seul",
            "reference": "la part des postes à pourvoir de « Les métiers en 2020 »"}
T1O_REUNION = {"tendance": "la tendance prolongée", "metiers2020": "« Les métiers en 2020 » puis « en 2022 » seuls",
               "reference": "la référence recalculée"}


def t1o_html() -> str:
    e = _t1p_json("edm-t1o-2012.json")
    if not e:
        return ""
    unknown = [k for k in e["par_concurrent"] if k not in T1O_NOMS]
    if unknown:
        raise ValueError(f"T1-p 2012: competitor without a name: {unknown}")

    def liste(ks):
        n = [esc(T1O_NOMS[k]) for k in ks]
        return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " et " + n[-1]
    ordre = [k for k in T1O_NOMS if k in e["par_concurrent"]]
    lignes = "".join(f'<tr><th scope="row" data-label="Concurrent">{esc(T1O_NOMS[k])}</th>'
                     f'<td data-label="Gain minimal détectable">{_gain(e["par_concurrent"][k]["edm"])}</td></tr>' for k in ordre)
    seuil = fr(100 * T1.SEUIL_NON_CONCLUANT, 0) + " %"
    if e["edm"] is None:
        conclu = (f"<p>Sur la grille prévue, le test ne réussit jamais dans {pc(e['puissance_visee'])} des simulations contre "
                  "tous les concurrents : il serait non concluant de toute façon.</p>")
    elif e["non_concluant"]:
        conclu = f"<p>Le plus grand de ces gains, {_gain(e['edm'])}, dépasse {seuil} : le test ne peut pas trancher.</p>"
    else:
        conclu = f"<p>Le plus grand de ces gains, {_gain(e['edm'])}, ne dépasse pas {seuil} : le test peut trancher.</p>"
    sans = [k for k in ordre if e["par_concurrent"][k]["puissance"]
            and e["par_concurrent"][k]["puissance"][0] >= e["puissance_visee"]]
    if sans:
        un = len(sans) == 1
        conclu += (f"<p>Le test réussit déjà sans aucune habileté ajoutée, dans au moins {pc(e['puissance_visee'])} des "
                   f"simulations, contre {'un concurrent' if un else 'deux concurrents' if len(sans) == 2 else 'ces concurrents'} : "
                   f"{liste(sans)}. Le gain minimal mesure alors surtout la faiblesse "
                   f"{'de ce concurrent' if un else 'de ces concurrents'} dans le monde simulé.</p>")
    out = f"""<h4>Une deuxième origine : 2012 (exploratoire)</h4>
<p>Le même test est refait depuis 2012, avec la seule projection publiée cette année-là : « Les métiers en 2020 » (Centre d'analyse
stratégique et Dares, mars 2012). Il prévoit l'évolution de l'emploi des {nb(e['familles'])} familles de métiers entre 2011-2012
et 2015-2016. Les recrutements jugés difficiles (BMO) ne sont publiés au niveau national qu'à partir de 2014, et l'étude de Frey et
Osborne date de 2013 : le module de 2012 n'a donc que la tendance et « Les métiers en 2020 ». Les règles ont été fixées par les
pré-enregistrements 8 et 9.</p>
<p>Ce test est <strong>exploratoire</strong> : l'emploi de 2004 à 2024 avait déjà été lu pour le test de 2015. Il ne compte pas
dans la règle de succès. Une limite de plus : la répartition des familles de 2012 entre les familles d'aujourd'hui reprend les
poids de 2014-2015, figés par le pré-enregistrement 5.</p>
<p>L'effet minimal détectable, calculé avant de lire le résultat ({nb(e['repetitions'])} simulations sur 2004-2012, graine
{e['graine']}) :</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>
<th scope="col">Gain minimal détectable</th></tr></thead><tbody>{lignes}</tbody></table></div>
{conclu}"""
    r = _t1p_json("t1o-2012-resultat.json")
    if not r:
        return out + "<p>Le résultat depuis 2012 n'est pas encore calculé : il sera publié ici.</p>"
    h4 = r["h4"]
    v = r["verdict"]
    if v not in ("réussi", "raté", "non concluant") or (e["non_concluant"] and v != "non concluant"):
        raise ValueError(f"T1-p 2012: verdict {v!r} disagrees with the published minimum detectable effect")
    rows = "".join(
        f'<tr><th scope="row" data-label="Concurrent">{esc(T1O_NOMS[k])}</th>'
        f'<td data-label="Gain mesuré">{_gain(c["gain"])}</td>'
        f'<td data-label="Gain au pire (5 % des tirages)">{_gain(c["gain_p5"])}</td>'
        f'<td data-label="Ordre des métiers">{"pas moins bon" if c["rangs_ok"] else "pas prouvé"}</td></tr>'
        for k in ordre for c in [h4["concurrents"][k]])
    bat = [k for k in ordre if h4["concurrents"][k]["gain_ok"]]
    pas = [k for k in ordre if not h4["concurrents"][k]["gain_ok"]]
    phrases = []
    if bat:
        phrases.append(f"Le module prévoit mieux que {liste(bat)} : son gain reste positif dans au moins 95 % des tirages.")
    if pas:
        phrases.append(f"Contre {liste(pas)}, l'écart n'est pas sûr : le gain peut être nul ou négatif.")
    cal = []
    for nom, nominal in (("couverture_50", 0.5), ("couverture_80", 0.8)):
        x = h4[nom]
        sens = "" if not x["rejetee"] else (" : ses fourchettes sont trop larges" if x["part"] > nominal else
                                           " : ses fourchettes sont trop étroites")
        cal.append(f"{pct(x['part'])} des familles tombent dans sa fourchette à {pct(nominal)}{sens}")
    out += f"""<p>Résultat depuis 2012 : <strong>{esc(v)}</strong> (exploratoire). La règle de succès est
{"remplie" if h4["regle"] else "manquée"}.</p>
<p>{" ".join(phrases)}</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>
<th scope="col">Gain mesuré</th><th scope="col">Gain au pire (5 % des tirages)</th><th scope="col">Ordre des métiers</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p>Justesse des fourchettes du module : {cal[0]} ; {cal[1]}. {"Elle n'est pas rejetée." if h4["calage_ok"] else "Elle est rejetée."}</p>"""
    ru = r.get("reunion_2012_2015")
    if ru:
        rr = "".join(f'<tr><th scope="row" data-label="Concurrent">{esc(T1O_REUNION[k])}</th>'
                     f'<td data-label="Gain mesuré">{_gain(ru[k]["gain"])}</td>'
                     f'<td data-label="Gain au pire (5 % des tirages)">{_gain(ru[k]["gain_p5"])}</td></tr>'
                     for k in T1O_REUNION if k in ru)
        out += f"""<details class="more-card"><summary>Les origines 2012 et 2015 réunies</summary>
<p>Les deux tests sont réunis dans un seul calcul : chaque tirage reprend des domaines de métiers, avec leurs familles aux deux
origines. Les scores de 2015 sont recalculés par le code figé du test de 2015 ; leurs moyennes sont celles du fichier publié. Ce
calcul est publié à part, sans verdict.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Concurrent</th>
<th scope="col">Gain mesuré</th><th scope="col">Gain au pire (5 % des tirages)</th></tr></thead><tbody>{rr}</tbody></table></div>
</details>"""
    return out


# owner, 2026-12-15: « simplifie la page de méthode … accessible au plus grand nombre … supprimer tout le jargon et
# l'historique du versioning » : /robustesse speaks to parents and lycéens; every test, model and version moved to
# /robustesse-technique (technique()), linked at the bottom. Every number below is read from the modules or the stored results.
T1_RESULTATS = ("t1p-resultat.json", "t1o-2012-resultat.json", "t1r-b-resultat.json")


def tests_passe() -> dict:
    """The stored verdicts of the three tests on the past (T1), read from their frozen files: {verdict: count}."""
    out: dict = {}
    for nom in T1_RESULTATS:
        r = _t1p_json(nom)
        if r and r.get("verdict"):
            out[r["verdict"]] = out.get(r["verdict"], 0) + 1
    return out


# owner, 2026-12-28: the job pages compare with 2019; this check, whose conclusion was kept in November 2026, starts in November 2022
AUTRE_DATE = "Les pages des métiers, elles, comparent les embauches à celles de 2019."


def embauches_simple() -> str:
    """The hirings check (validation_html) told in plain sentences, same rules as validation_html. Audit round 3: the OIT
    measure is the one compared (not the whole AI part), and the 30-49 comparison said in words a class can follow."""
    v = RJ.validation()
    if not v:
        return ""
    j, r = v["jeunes"], v["jeunes_moins_30_49"]
    sens = lambda x: -1 if x <= -VAL_LIEN else 1 if x >= VAL_LIEN else 0  # noqa: E731
    so, sl = sens(j["oit"]), sens(j["lift"])
    debut = (f"<strong>Sur les embauches récentes.</strong> Nous avons comparé la mesure de l'IA de l'Organisation internationale du travail aux embauches de jeunes en "
             f"contrat à durée indéterminée, de {_mois(v['reference'])} à {_mois(v['mois'])}.")
    if so == sl == -1:
        meme_age = abs(r["oit"]) < VAL_AGE and abs(r["lift"]) < VAL_AGE
        # Codex: jeunes_moins_30_49 is young - mid, so its sign says which age fell more (same rule as validation_html)
        suite = ("Les métiers les plus exposés ont davantage réduit ces embauches. Mais ils ont autant réduit celles des 30-49 "
                 "ans : ce n'est donc pas propre aux jeunes, et on ne sait pas si l'IA y est pour quelque chose." if meme_age else
                 "Les métiers les plus exposés ont moins embauché de jeunes, et plus que pour les 30-49 ans. C'est un signal à "
                 "suivre, pas encore une preuve que l'IA en est la cause." if r["lift"] < 0 else
                 "Les métiers les plus exposés ont moins embauché de jeunes, mais moins que pour les 30-49 ans : ce n'est donc "
                 "pas propre aux jeunes, et on ne sait pas si l'IA y est pour quelque chose.")
    elif so == sl == 1:
        suite = "Les métiers les plus exposés ont plutôt plus embauché de jeunes. Cela ne prouve pas que l'IA en est la cause."
    else:
        suite = "Le lien entre l'exposition et ces embauches est faible ou incertain."
    return f"<li>{debut} {suite} {AUTRE_DATE}</li>"


def passe_simple() -> str:
    """The tests on the past in one plain item, from the stored verdicts (audit round 3: the method in preparation is the
    same one as nouvelle_simple, and what it did not beat is the public forecasts, not the trend)."""
    t = tests_passe()
    if not t:
        return ""
    n = sum(t.values())
    if t.get("non concluant") == n:
        verdict = ("Ces tests manquent de données pour trancher : rien ne prouve encore qu'elle fasse mieux que les "
                   "prévisions publiques existantes.")
    elif t.get("réussi") == n:
        verdict = "Ils sont réussis, sur des données déjà connues : il faudra le confirmer sur de nouvelles années."
    else:
        verdict = "Les résultats sont partagés : elle n'a pas encore prouvé qu'elle fait mieux que les prévisions publiques."
    return (f"<li><strong>Sur le passé.</strong> Nous préparons aussi une meilleure mesure des embauches prévues. Nous l'avons "
            f"testée {nb(n)} fois sur des années passées : aurait-elle annoncé les métiers qui ont ensuite recruté ? {verdict} "
            "Le plus souvent, elle ne fait pas nettement mieux qu'une partie du calcul affiché, refaite avec les chiffres de l'époque. La question sur l'IA ne peut pas être testée ainsi : les IA qui écrivent des textes "
            "sont trop récentes.</li>")


def _sur100(x: float) -> str:
    return f"{round(100 * x)} sur 100"


def _barre(p: dict) -> int:
    """The judged formations' kept share against the bar of our own rule: -1 under, 1 over, 0 when the bar lies inside the margin of
    the published mean (v63, 1): the seed must not choose the sentence."""
    e = p["meme_juges"] - RD.SAME_MIN
    return 0 if abs(e) <= (p.get("marge") or 0) else 1 if e > 0 else -1


def stabilite_simple() -> str:
    """The messages' own stability (v62: the whole rule re-run with other central weights), said plainly: never « réussi », the
    kept answers are mostly silent by rule."""
    m = _messages_mesures()
    p = m.get("reprises") or {}
    if p.get("meme_juges") is None or p.get("nets_gardes") is None:
        return ""
    seuil = RD.SAME_MIN
    juge = {-1: f"C'est moins que les {_sur100(seuil)} que demande notre propre règle.", 1: f"C'est plus que les {_sur100(seuil)} que demande notre propre règle.",
            0: f"C'est à peu près ce que demande notre propre règle : {_sur100(seuil)}."}[_barre(p)]
    opp = ("Aucune n'est passée au message opposé." if not p.get("opposes") else
           "Quelques formations sont même passées au message opposé.")
    o = m.get("exposition_ocde") or {}
    oc = o.get("nets_gardes")
    autre = (f" Avec une autre mesure de l'IA, celle de l'OCDE, seulement {_sur100(oc)} seraient gardés." if oc is not None and oc < 0.6 else
             f" Avec une autre mesure de l'IA, celle de l'OCDE, {_sur100(oc)} seraient gardés." if oc is not None else "")
    if oc is not None and o.get("favorables_gardes") is not None and o.get("regarder_gardes") is not None:      # the mean of 41 hid a zero
        f100, r100 = round(100 * o["favorables_gardes"]), round(100 * o["regarder_gardes"])
        fav = "Aucun message favorable ne le serait" if not f100 else f"Ce serait le cas de {f100} messages favorables sur 100"
        autre += f" {fav}, contre {r100} messages « à regarder » sur 100."
    return (f"<li><strong>La stabilité des messages.</strong> Nous avons refait toute la règle avec d'autres poids. Parmi les formations "
            f"que nous pouvons juger, {_sur100(p['meme_juges'])} gardent la même réponse. {juge} Parmi les seuls messages nets, "
            f"{_sur100(p['nets_gardes'])} sont gardés. {opp}{autre} Nous avons écrit cette règle après avoir vu les données : seuls des chiffres nouveaux pourront la vérifier. "
            "<strong>Un message stable n'est pas un message vrai.</strong></li>")


def nouvelle_simple() -> str:
    """The new, fuller method: said shown or not, from the stored gate (robustesse_v16)."""
    st = V16.stored() or {}
    porte = (st.get("classes") or {}).get("porte") or {}
    if not porte:
        return ""
    if porte.get("franchie"):
        return ("<li><strong>En préparation.</strong> Un autre classement, plus complet, a passé ses tests. Elle part de l'emploi et des salaires observés "
                "des diplômés de chaque formation.</li>")
    t3 = (st.get("classes") or {}).get("t3") or {}
    garde = (f" Quand on modifie un peu ses réglages, environ {round(10 * t3['meme_classe'])} formations sur 10 "
             "gardent leur niveau, mais pas encore les 9 sur 10 demandés." if t3.get("meme_classe") else "")
    return ("<li><strong>En préparation.</strong> Un autre classement, plus complet, part de l'emploi et des salaires observés "
            f"des diplômés de chaque formation. Il n'est pas encore affiché.{garde} Il ne sera montré que s'il tient sur des "
            "chiffres nouveaux.</li>")


def _reponses_html() -> str:
    """The four answers, with the share of the formations that get each (stored counts; no figure before the build)."""
    m = _messages_mesures()
    c, n = m.get("comptes") or {}, m.get("n") or 0
    tot = {"favorable": c.get("favorable", 0), "regarder": c.get("regarder", 0),
           "pas_net": sum(c.get(k, 0) for k in RM.CAUSES["pas_net"]), "non_calcule": sum(c.get(k, 0) for k in RM.CAUSES["non_calcule"])}
    texte = {"favorable": "En moyenne, ses métiers sont moins exposés à l'IA générative que ceux de plus de la moitié des autres formations. "
                          "Leurs besoins de recrutement sont plus forts.",
             "regarder": "En moyenne, ses métiers sont plus exposés à l'IA générative que ceux de plus de la moitié des autres formations. "
                         "Leurs besoins de recrutement sont plus faibles.",
             "pas_net": "Ses métiers se situent au milieu, ou nos mesures ne vont pas toutes dans le même sens.",
             "non_calcule": "Ses métiers dépendent trop des études suivantes, sont trop divers, ou sont trop peu nombreux."}
    return "".join(f"<li><strong>« {esc(MESSAGE_TITRES[k])} »"
                   f"{f' ({round(100 * tot[k] / n)} % des formations)' if n else ''}.</strong> {texte[k]}</li>\n" for k in RM.MESSAGES)


def page() -> str:
    """/robustesse: the method for parents and lycéens (owner, 2026-12-15), no jargon, no version history. Pre-registration v62: a
    formation gets one of two messages, or no trend, with what each means and what to do; the job pages keep their five levels;
    the limits a family needs, the details folded, the exact weights last."""
    wi = RJ.W_IA / (RJ.W_IA + RJ.W_DEM)
    p1, p2 = RF.ECHELLE_PARTS
    e1, e2, e3 = pc(p1), pc(p2 - p1), pc(1 - 2 * p2)
    ans = sorted(RJ.SOURCE_YEAR.values())
    m = _messages_mesures()
    listes, gardes = (m.get("assemblages") or {}).get("favorable"), (m.get("reprises") or {}).get("nets_gardes")
    memes = " Trois d'entre elles ont exactement les mêmes mesures." if listes == 10 else ""       # the frozen file's three V3X71 lists
    fragile = (f"<li><strong>Le message favorable est le plus fragile.</strong> Il repose sur {nb(listes)} listes de métiers seulement, et le hasard en "
               f"donnerait presque autant.{memes}</li>\n" if listes else "")
    perdus = (f" Si nous refaisions toute la règle avec d'autres poids, environ {round(10 * (1 - gardes))} messages sur 10 disparaîtraient." if gardes is not None else "")
    if gardes is not None:
        fragile += (f"<li>Un message peut dépendre de nos réglages : quand nous refaisons toute la règle avec d'autres poids de départ, "
                    f"{round(100 * (1 - gardes))} messages nets sur 100 disparaissent.</li>\n")
    verifs = stabilite_simple() + embauches_simple() + passe_simple() + nouvelle_simple()
    return f"""<h1>Comment on calcule la robustesse 2035</h1>
<p><strong>En bref.</strong> La robustesse 2035 regarde les métiers auxquels mène une formation. Elle pose deux questions. Ces
métiers sont-ils plus ou moins exposés à l'intelligence artificielle (IA) générative que les autres ? Leurs besoins de recrutement d'ici
2035 sont-ils plus forts ou plus faibles ?</p>
<p>La page d'une formation ne donne un message que si la formation garde sa place, parmi les mieux ou les moins bien placées, quand
nous changeons un peu le calcul. Sinon, elle le dit et ne tranche pas.{perdus}</p>
<p>« Exposé » veut dire que l'IA peut faire ou aider une partie des tâches, pas que le métier va disparaître. C'est une estimation sur des métiers, pas une note sur vous, ni une chance d'admission, ni une promesse d'emploi.</p>
<h2>Les quatre réponses possibles</h2>
<ul>
{_reponses_html()}</ul>
<p class="muted small">Ces parts ne comptent pas les offres qui reprennent le message d'un diplôme, comme celles en apprentissage.</p>
<h2>À retenir</h2>
<ul>
<li>« Métiers à regarder de près » n'est pas une raison d'abandonner une formation qui vous plaît. Ce message pose une question
sur ses métiers, pas sur elle.</li>
<li>« Signaux plutôt favorables » n'est pas une promesse d'emploi.</li>
<li><strong>« Pas de tendance » n'est ni un bon ni un mauvais signe.</strong> C'est la réponse la plus fréquente. Le
silence sur une licence ou une prépa ne veut pas dire qu'elle est mieux placée qu'un BTS à regarder de près.</li>
<li>Ce repère ne juge ni l'établissement ni ce que deviennent ses anciens élèves : un même BTS a le même message dans tous les
lycées qui le proposent. Regardez plutôt, sur la page de la formation, l'emploi de ses diplômés quand il est publié.</li>
<li>Personne ne sait encore quels métiers l'IA changera d'ici 2035. Nous n'avons pas encore pu vérifier ces messages sur l'emploi des
diplômés.</li>
</ul>
<h2>En trois phrases, pour les parents et les enseignants</h2>
<p>La robustesse 2035 compare les métiers des formations sur deux questions : leur exposition à l'IA générative et leurs besoins de
recrutement. Elle ne donne un message que si la formation garde sa place, parmi les mieux ou les moins bien placées, quand nous changeons un peu le
calcul. Elle sert à poser des questions sur les métiers
visés, pas à retirer un vœu qui plaît.</p>
<h2>Votre vœu dit « Métiers à regarder de près » : que faire ?</h2>
<ul>
<li><strong>Ce que cela veut dire :</strong> en moyenne, ses métiers sont plus exposés à l'IA générative que ceux de plus de la moitié des autres
formations. Leurs besoins de recrutement sont plus faibles.</li>
<li><strong>Ce que cela ne veut pas dire :</strong> cela ne veut pas dire que le métier va disparaître, ni que la formation est
moins bonne.</li>
<li><strong>Trois questions à vous poser :</strong> quels métiers comptent dans le calcul ? Lequel visez-vous ? Une formation proche
mène-t-elle à d'autres métiers ? La page de la formation donne ses métiers un par un, avec les deux réponses de chacun. Quand la liste
manque, regardez la fiche Onisep du diplôme.</li>
<li>Pour la troisième question, tapez le domaine dans la recherche du site, par exemple « informatique », et ouvrez d'autres
formations.</li>
<li>Si la formation vous plaît, gardez-la dans vos vœux. Parlez-en à votre professeur principal ou à un psychologue de l'Éducation
nationale, au lycée ou dans un centre d'information et d'orientation (CIO).</li>
</ul>
<h2>Un exemple</h2>
<p>Cet exemple est inventé pour expliquer. Une formation mène à trois métiers. En moyenne, ils sont plus exposés à l'IA que ceux de plus
de la moitié des autres formations, et leurs besoins de recrutement sont plus faibles. Elle reçoit « Métiers à regarder de près ». L'un des trois
recrute pourtant beaucoup : si c'est celui que vous visez, le message vous concerne moins.</p>
<h2>Comment on calcule</h2>
<ul>
<li><strong>Pour un métier :</strong> on combine les deux questions, l'IA un peu plus que les besoins de recrutement.</li>
<li><strong>Pour une formation :</strong> on fait la moyenne de ses métiers, puis on la compare à celle de toutes les autres
formations. Les licences et les prépas y sont aussi, pas seulement les BTS et les BUT.</li>
<li><strong>Un message demande quatre conditions.</strong> La formation est parmi les {pc(RM.PART)} les mieux placées, ou les {pc(RM.PART)}
les moins bien placées. Elle y reste dans au moins {round(10 * RM.TENUE)} essais sur 10 quand on change les poids au hasard.</li>
<li>Elle y reste aussi dans six autres calculs, où une source est retirée ou remplacée ; celle de l'OCDE est seulement montrée. Enfin, ses deux réponses, sur l'IA et sur les
recrutements, vont toutes les deux dans le sens du message.</li>
<li>Ces essais portent sur la place de la formation, pas sur chacune des deux réponses, dont l'écart peut être petit.</li>
<li><strong>Quand nous ne jugeons pas :</strong> les licences, les formations reliées à une longue liste de métiers partagée, et celles
qui ont moins de {_NOMBRES.get(RM.MIN_DISTINCTS, RM.MIN_DISTINCTS)} métiers différents. Un diplôme fait pour un seul métier, comme orthoprothésiste, peut avoir un
message.</li>
<li>Nous ne jugeons pas non plus une formation dont les métiers viennent d'une autre fiche que la sienne : celle d'une formation
voisine, ou d'un diplôme du même nom.</li>
<li><strong>La page d'un métier</strong> garde cinq niveaux, qui disent sa place parmi les métiers. Les voici : très robuste ({e1} des métiers),
robuste ({e2}), dans la moyenne ({e3}), plus exposé ({e2}) et très exposé ({e1}).</li>
</ul>
<h2>À quel point c'est fiable</h2>
<ul>
<li>Quand la page de la formation publie l'emploi de ses diplômés, regardez-le d'abord : c'est un chiffre observé, pas une
prévision.</li>
{fragile}<li>Avec une autre mesure de l'IA, celle de l'OCDE, certaines formations perdent leur place : leur page le dit. D'autres gardent leur place,
mais une autre condition de notre règle ne tient plus : leur page ne le dit pas.</li>
<li>Depuis 2022, les métiers les plus exposés ont moins recruté. Le lien avec l'IA n'est pas prouvé.</li>
<li>La plupart des postes prévus d'ici 2035 remplacent des départs : ce ne sont pas des emplois en plus. Un grand métier peut offrir beaucoup de
postes avec un taux faible.</li>
<li>La question sur l'IA porte sur les IA qui écrivent des textes ou répondent à des questions. Les robots, les machines, les
salaires, les conditions de travail et les budgets publics ne sont pas comptés.</li>
<li>La comparaison est nationale : elle ne tient pas compte de votre région. Les sources datent de {ans[0]} à {ans[-1]}. L'IA
change vite : un message peut changer d'une année à l'autre.</li>
<li>Aucun spécialiste extérieur n'a encore relu cette méthode.</li>
</ul>
<details><summary>Quels métiers pour quelle formation ?</summary>
<ul>
<li>BTS, BUT et la plupart des diplômes : les métiers que l'Onisep, le service public d'information sur les métiers, relie au
diplôme. À défaut, ceux de sa fiche officielle de diplôme.</li>
<li>Licence : ses métiers dépendent beaucoup du master choisi ensuite. Nous ne donnons donc pas de tendance d'ensemble.</li>
<li>Prépa et formations sans fiche : les métiers dont les études peuvent commencer par ce type de formation. Ce lien est trop large pour
donner une tendance.</li>
<li>Chaque métier mesuré compte autant, quel que soit le nombre de diplômés qui y vont.</li>
<li>Une offre en apprentissage du même diplôme reprend le message de ce diplôme.</li>
</ul>
</details>
<details><summary>D'où viennent les chiffres ?</summary>
<ul>
<li>L'IA : l'Organisation internationale du travail, une agence de l'ONU, dit à quel point le travail de chaque métier est exposé à l'IA.
Une étude d'Anthropic, une entreprise d'IA, compte aussi dans cette question. Elle lit des conversations anonymes avec
son assistant, dans le monde entier : l'IA y aide-t-elle, ou fait-elle toute la tâche ? Comme elle vient d'une entreprise d'IA, elle est toujours
croisée avec la mesure publique de l'Organisation internationale du travail. Rien ne vient des personnes qui utilisent ce site.</li>
<li>Les postes prévus : les prévisions du Cedefop, une agence de l'Union européenne, pour la France et par grands groupes
de métiers, vont jusqu'en 2035. L'étude « Les métiers en 2030 » de l'État, plus détaillée, s'arrête en 2030.</li>
<li>Les recrutements difficiles, relevés par France Travail : plus les employeurs peinent à recruter, plus le métier est jugé
recherché. Un métier peut aussi peiner à recruter parce qu'il paie mal : cette source ne compte que pour {pc(RJ.W_BMO)} de la
question sur les recrutements.</li>
<li>Sans information sur l'IA, un métier ne compte pas dans la moyenne de ses formations. Si une source sur les postes manque, on
calcule avec les autres et la confiance baisse.</li>
</ul>
</details>
<details><summary>Et le « Détail du calcul » d'une formation ?</summary>
<p>Sur la page d'une formation, le volet « Détail du calcul » montre un score sur 100. Ce n'est pas lui qui donne le message. Il
ajoute aux métiers visés leur variété et ce qu'on sait faire et qui sert dans d'autres métiers. Pour une licence, il ajoute l'emploi
stable des diplômés de master {INS.SERVED_HORIZON} mois après.</p>
<p>La confiance y est aussi. Elle dit si les informations sur ses métiers sont complètes, récentes et d'accord entre elles. Si elle est
trop basse, la page écrit « données insuffisantes » et ne donne aucun message.</p>
</details>
<details><summary>Ce que nous avons vérifié</summary>
<p>En résumé : rien n'est encore prouvé, et nous continuons à vérifier. Il y a trois calculs : les messages affichés, et deux
méthodes en préparation, qui ne sont pas montrées.</p>
<ul>
{verifs}
</ul>
</details>
<details><summary>Les poids exacts</summary>
<ul>
<li>Pour un métier, la question sur l'IA compte pour {pc(wi)}, celle sur les recrutements pour {pc(1 - wi)}.</li>
<li>Le message d'une formation ne lit que ses métiers. Leur variété n'y compte pas.</li>
<li>Le « Détail du calcul » ajoute d'autres parties. Les métiers visés comptent pour {pc(RF.W_JOBS)}.
L'emploi des diplômés compte pour {pc(RF.W_INS)}, pour une licence seulement. La diversité des débouchés compte pour
{pc(RF.W_DIV)}. Les compétences transférables comptent pour {pc(RF.W_COMP)} : ce qu'on sait faire et qui sert ailleurs. Quand
une partie manque, on calcule avec les autres.</li>
</ul>
</details>
<p class="muted small">Pour en parler avec quelqu'un, voyez <a href="/#/info/aide">Se faire aider</a>. Pour les spécialistes :
<a href="/#/info/robustesse-technique">la méthode détaillée, ses tests et ses versions</a>.</p>"""


# the clear mixes whose fragility is said by name -> their first formation, the key of the stored `reprises.assemblages`
ASSEMBLAGES_FRAGILES = {"mco": "10032", "tc": "10015", "froid": "11411", "mlt": "10963", "ifsi": "23015"}


def inconnues_html() -> str:
    """What stays unknown (section 5 of the verdict that wrote v62). The shares of the admits follow the stored block; the other figures
    were measured once, on the messages frozen in docs/robustesse/messages-v62.json, and are dated."""
    q = ((_messages_mesures().get("alarmes") or {}).get("admis_a_regarder")) or {}
    qui = (f"<li><strong>Qui reçoit « Métiers à regarder de près » ?</strong> Parmi les admis de 2025, {pct(q['pro'])} des bacheliers professionnels, "
           f"{pct(q['techno'])} des bacheliers technologiques et {pct(q['general'])} des bacheliers généraux. L'écart vient aussi de nos silences : les "
           "licences ne sont pas jugées. Le silence sur une licence ou une prépa ne veut pas dire qu'elle est mieux placée.</li>"
           if all(q.get(k) is not None for k in ("pro", "techno", "general")) else "")
    t = ((_messages_mesures().get("reprises") or {}).get("assemblages")) or {}
    dit = {k: f"{round(100 * t[c])} essais sur 100" for k, c in ASSEMBLAGES_FRAGILES.items() if t.get(c) is not None}
    tenue = (f" Quand nous refaisons la règle avec d'autres poids, il tient dans {dit['mco']}. Pour le BUT Techniques de "
             f"commercialisation, c'est {dit['tc']}." if {"mco", "tc"} <= set(dit) else "")
    ifsi = f" Pour elles, ce message tient dans {dit['ifsi']}." if "ifsi" in dit else ""
    peu = (f"<li><strong>Deux messages tiennent rarement.</strong> Le BTS Fluides, énergies, domotique option froid garde son message « plutôt "
           f"favorable » dans {dit['froid']}. Le BUT Management de la logistique et des transports garde le sien, « à regarder », dans "
           f"{dit['mlt']}.</li>" if {"froid", "mlt"} <= set(dit) else "")
    return f"""
<h3>Ce que nous ne savons pas</h3>
<p>Ces chiffres ont été mesurés en décembre 2026, sur les messages gelés.</p>
<ul>
<li><strong>Un message stable n'est pas un message vrai.</strong> Personne ne sait encore quels métiers l'IA changera d'ici 2035.</li>
<li><strong>Le message favorable repose sur peu de choses.</strong> Il vient de 10 listes de métiers seulement, dont trois ont
exactement les mêmes mesures. Les formations d'infirmier (IFSI) font 58 % des formations concernées.{ifsi}</li>
<li><strong>Tout dépend aussi des formations comparées.</strong> Si nous ne comparions que les BTS et les BUT entre eux, 7 des 21 listes
concernées n'auraient plus de message. Le BTS Management commercial opérationnel et le BTS Négociation et digitalisation de la relation client
en font partie.</li>
<li>Nous avons aussi distribué les métiers au hasard, 15 fois. La règle donnait alors 3,4 % de messages favorables en moyenne, et
jusqu'à 7,5 %. Les vraies données en donnent 4,5 % : pas plus que le hasard.</li>
<li>Pour « Métiers à regarder de près », le hasard donnait 4,3 % en moyenne et 10,5 % au plus. Les vraies données en donnent 11,8 %.</li>
<li><strong>Le plus gros message est discuté.</strong> Il touche les 350 BTS Management commercial opérationnel. L'OCDE ne le confirme
pas.{tenue}</li>
{peu}
<li><strong>L'IA et les embauches.</strong> Depuis 2022, les métiers les plus exposés ont moins recruté. Le lien
avec l'IA n'est pas prouvé.</li>
<li>Notre mesure des besoins de recrutement n'a pas de lien visible avec les embauches depuis 2022. La corrélation est de +0,03, avec un
intervalle de −0,16 à +0,23.</li>
<li><strong>Ce qui n'est pas compté :</strong> les robots et les machines, les salaires, les conditions de travail, les budgets publics.</li>
<li><strong>L'emploi publié dépend d'abord du secteur.</strong> Tous les BTS « à regarder » sont des BTS de services. À l'intérieur des
services, il y a trop peu de diplômes pour conclure.</li>
{qui}
<li>Aucun spécialiste extérieur n'a encore relu cette méthode.</li>
</ul>"""


def messages_html() -> str:
    """/robustesse-technique: the rule of pre-registration v62 (every number read from robustesse_message), what it gives, its
    published measures, what the next two tests will decide. The figures follow the stored block."""
    lect = "".join(f"<li>{esc(LECTURE_NOMS[k])}</li>" for k in RM.LECTURES)
    m = _messages_mesures()
    out = f"""<h2>Le message d'une formation</h2>
<p>Depuis l'hiver 2026-2027, une formation ne se lit plus en cinq niveaux. Elle reçoit un message net, ou un silence expliqué. La règle a
été écrite après avoir vu les données : seuls de nouveaux chiffres pourront la valider (pré-enregistrements 62 et 63).</p>
<p>La formation n'est pas jugée dans quatre cas. C'est une licence ou une licence option santé. Ses métiers viennent d'un lien par famille
de formations. Ou elle a moins de {_NOMBRES.get(RM.MIN_DISTINCTS, RM.MIN_DISTINCTS)} métiers distincts, sauf si le diplôme est fait pour un seul métier.
Quatrième cas : ses métiers viennent d'une formation voisine, de la fiche d'un diplôme du même nom ou d'une certification.</p>
<p>Un message net demande quatre conditions, toutes à la fois :</p>
<ul>
<li>la moyenne des scores de ses métiers est parmi les {pc(RM.PART)} les plus hautes, ou les {pc(RM.PART)} les plus basses ;</li>
<li>elle y reste dans au moins {pc(RM.TENUE)} de {nb(RM.TIRAGES)} tirages des poids ;</li>
<li>elle y reste dans chacune des six lectures ci-dessous ;</li>
<li>l'exposition brute à l'IA et la demande de ses métiers sont toutes deux du bon côté de la formation médiane.</li>
</ul>
<p>Les six lectures :</p>
<ul>{lect}</ul>
<p>La mesure de l'OCDE est montrée, jamais décisive : quand la formation y perd sa place, sa page le dit. Une formation qui garde sa place peut
pourtant perdre son message si toute la règle est refaite avec cette mesure : sa page ne le dit pas.</p>
<p>Chaque métier de la liste reçoit deux réponses. Son exposition à l'IA est « plus faible » sous {fr(RF.COUPES_EXPOSITION[0], 2)} et « plus
forte » à partir de {fr(RF.COUPES_EXPOSITION[1], 2)}. Ses besoins de recrutement sont « plus faibles » sous {fr(RF.COUPES_DEMANDE[0], 1)} et « plus forts » à
partir de {fr(RF.COUPES_DEMANDE[1], 1)}, sur 100.</p>"""
    if m.get("n"):
        c, a = m["comptes"], m.get("assemblages") or {}
        lignes = (("Signaux plutôt favorables", c.get("favorable", 0), nb(a.get("favorable", 0))),
                  ("Métiers à regarder de près", c.get("regarder", 0), nb(a.get("regarder", 0))),
                  ("Pas de tendance nette", sum(c.get(k, 0) for k in RM.CAUSES["pas_net"]), "—"),
                  ("Pas de tendance calculée", sum(c.get(k, 0) for k in RM.CAUSES["non_calcule"]), "—"))
        rows = "".join(f'<tr><td data-label="Réponse">{esc(t)}</td><td data-label="Formations">{nb(v)} ({fr(100 * v / m["n"], 1)} %)</td>'
                       f'<td data-label="Listes de métiers">{x}</td></tr>' for t, v, x in lignes)
        out += f"""
<h3>Ce que la règle donne</h3>
<p>Parmi les {nb(m['n'])} formations qui ont leur propre calcul. Beaucoup partagent la même liste de métiers : le nombre de listes différentes
dit mieux sur quoi repose un message.</p>
<table class="stack"><thead><tr class="stack-head"><th scope="col">Réponse</th><th scope="col">Formations</th>
<th scope="col">Listes de métiers</th></tr></thead><tbody>{rows}</tbody></table>"""
        p, oc, li = m.get("reprises") or {}, m.get("exposition_ocde") or {}, m.get("exposition_lift") or {}
        mes = [("Toute la règle refaite avec d'autres poids : même réponse, toutes les formations", p.get("meme")),
               (f"Même mesure, sur les {nb(m['juges'])} formations que la règle peut juger", p.get("meme_juges")),
               ("Même mesure, messages nets gardés", p.get("nets_gardes")),
               ("dont « plutôt favorables »", p.get("favorables_gardes")), ("dont « à regarder »", p.get("regarder_gardes")),
               ("L'OCDE comme mesure centrale : messages nets gardés", oc.get("nets_gardes")),
               ("dont « plutôt favorables » (OCDE)", oc.get("favorables_gardes")), ("dont « à regarder » (OCDE)", oc.get("regarder_gardes")),
               ("Le LIFT comme mesure centrale : messages nets gardés", li.get("nets_gardes")),
               ("dont « plutôt favorables » (LIFT)", li.get("favorables_gardes")), ("dont « à regarder » (LIFT)", li.get("regarder_gardes"))]
        bar = ("" if p.get("meme_juges") is None or p.get("marge") is None else
               f"La deuxième ligne vaut {fr(100 * p['meme_juges'], 1)} %, à {fr(100 * p['marge'], 1)} point près. Notre barre est de {pct(RD.SAME_MIN)} : "
               + {-1: "cette mesure est en dessous.", 0: "cette mesure est à peu près à la barre.", 1: "cette mesure est au-dessus."}[_barre(p)])
        rows = "".join(f'<tr><td data-label="Mesure">{esc(t)}</td><td data-label="Résultat">{pct(v)}</td></tr>' for t, v in mes if v is not None)
        out += f"""
<h3>Les messages tiennent-ils ?</h3>
<table class="stack"><thead><tr class="stack-head"><th scope="col">Mesure</th><th scope="col">Résultat</th></tr></thead><tbody>{rows}</tbody></table>
<p>La règle a été refaite {nb(p.get('n') or 0)} fois. {bar}</p>
<p>Passages au message opposé : {nb(p.get('opposes') or 0)}. L'OCDE ne confirme pas {nb(m.get('ocde_non_confirmes') or 0)} messages nets.</p>
<p>La première ligne ne veut pas dire que notre test de stabilité est réussi : beaucoup de formations gardent leur réponse parce que la
règle ne les juge jamais. Le test sur le passé, T1-p, reste non concluant.</p>"""
    if EMPREINTE_MESSAGES:
        a = m.get("test_a") or {}
        rate = (f"<p><strong>Le test A est raté sur les dernières données.</strong> {nb(a['gardees'])} formations sur {nb(a['formations'])} et "
                f"{nb(a['assemblages_gardes'])} listes sur {nb(a['assemblages'])} gardent leur message. {nb(a['opposees'])} formations passent au message opposé.</p>\n"
                if a and not a.get("reussi") else "")
        out += f"""
<h3>Les deux tests à venir</h3>
<p>Les messages d'aujourd'hui sont gelés dans un fichier daté. Empreinte SHA-256 : <code class="empreinte">{esc(EMPREINTE_MESSAGES)}</code>.</p>
<ul>
<li>Test A, lu à chaque nouvelle livraison d'une source : au moins 90 % des formations et 21 des 23 listes de métiers doivent garder leur
message. Aucune ne doit passer à l'opposé. Une formation toujours sur Parcoursup, mais qui a perdu son message, ne l'a pas gardé. Un deuxième échec de suite
retire les deux messages : nous le ferons à la main.</li>
<li>Le test A est exigeant : perdre une seule grande liste, comme le BTS Management commercial opérationnel ou les IFSI, suffit à le rater.</li>
<li>Test B, quand la Dares publiera l'emploi de 2027 : les métiers « plutôt favorables » ont-ils gagné plus d'emplois que les métiers « à
regarder » ? S'il est réfuté, les deux messages sont retirés.</li>
<li>Le test B lit l'emploi total, pas les recrutements qui remplacent des départs. Il compare surtout la santé et le bâtiment à la gestion, au
commerce, à la banque et aux transports.</li>
</ul>
{rate}<p>Le test B sera le plus souvent indécis. Avec un vrai écart de 1,5 point par an, il conclurait « confirmé » dans 27 % des cas
environ. S'il n'y avait aucun écart, il ne le montrerait que dans 17 % des cas environ : un résultat indécis ne validera donc rien. Un écart existait déjà par le passé, de 2012-2014 à 2022-2024 : +1,2 point par an, sans certitude statistique.</p>"""
    return out + inconnues_html()


def technique() -> str:
    """/robustesse-technique: the full method, every test and the model versions (the former /robustesse page)."""
    lo, hi = pc(RJ.REPERE_SHARE), pc(1 - RJ.REPERE_SHARE)
    # the JOBS' five levels (v62: a formation has a message), read from the module's constants (never typed here)
    p1, p2 = RF.ECHELLE_PARTS
    e1, e2, e3 = pc(p1), pc(p2 - p1), pc(1 - 2 * p2)
    versions = "".join(f"<li><strong>{esc(v)}</strong> ({esc(d)}) : {esc(t)}</li>" for v, d, t in CHANGELOG)
    return f"""<h1>Robustesse 2035 : la méthode détaillée</h1>
<p class="muted small">Cette page est écrite pour les spécialistes. La <a href="/#/info/robustesse">version simple</a> explique la méthode en quelques minutes.</p>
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
<li>Trois scénarios sont calculés : IA accélérée, central, transition bas-carbone. La page d'un métier montre le niveau du
scénario central, et l'autre niveau quand un scénario en donne un différent.</li>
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
niveau, jamais le score. Pour un métier, c'est aussi un niveau parmi cinq, avec les mêmes parts, parmi les métiers estimés.
Le repère des {lo} les plus robustes et des {lo} les moins robustes reste dans « Détail du calcul ».</p>
<p>Pour une formation, la page montre un message, ou dit qu'il n'y en a pas. Les parts des cinq niveaux d'un métier :</p>
<ul>
<li>Très robuste : les {e1} les plus robustes.</li>
<li>Robuste : les {e2} suivants.</li>
<li>Dans la moyenne : les {e3} du milieu.</li>
<li>Plus exposé : les {e2} suivants.</li>
<li>Très exposé : les {e1} les plus exposés aux changements.</li>
</ul>
<p>Pour une formation, le score sur 100 reste dans « Détail du calcul ». Son rang dans sa filière et parmi toutes les formations n'est
plus affiché : il aurait contredit un message, ou un silence.</p>
<p>Certains diplômes préparent à une seule profession, comme orthophoniste ou opticien. La page nomme ce métier et donne ses deux
réponses.</p>
<p>Quand les métiers comptés arrivent après d'autres études, la page le dit.</p>
{messages_html()}
<h2>La confiance</h2>
<p>La confiance est la plus faible de quatre mesures : la fraîcheur des sources, la part de liens observés, l'accord entre les
sources et la part des éléments présents. En dessous de {esc(str(RJ.CONF_LOW).replace(".", ","))} sur 1, la page dit « données
insuffisantes » et ne montre aucun chiffre.</p>
<p>Trois contrôles ne changent jamais le score. La mesure de l'OCDE, l'usage réel de l'IA et l'indice du LIFT (HEC Paris) sont
comparés à l'OIT par le rang du métier. Au-delà de {round(100 * RJ.RANK_GAP)} points d'écart entre les deux places, la confiance
baisse, sans descendre sous {esc(str(RJ.RANK_FLOOR).replace(".", ","))}.</p>
<p>L'indice du LIFT a ses limites. Les notes ont été données par un modèle d'IA, pas par des experts des métiers. Elles décrivent
ce que l'IA savait faire en avril 2026. Seuls les salariés sont comptés.</p>
<h2 id="embauches-jeunes">Les embauches des jeunes</h2>
<p>La page d'un métier compare aussi les embauches de jeunes en CDI (21-29 ans) à celles de 2019. C'est une estimation de SupCompass,
d'après des données de la Dares, lissées par le <a href="https://heclift.github.io/website/ai-trackers/metiers-exposes/" target="_blank" rel="noopener">LIFT (HEC
Paris)</a>. Lisser, c'est gommer les hauts et les bas d'un mois à l'autre pour ne garder que la tendance.</p>
<p>Ces données ne comptent que le secteur privé, hors agriculture, intérim et particuliers employeurs. Les indépendants n'y sont pas. Quand
ils sont au moins un quart de la famille de métiers, la page le dit. Elle le dit aussi quand l'État, les collectivités (mairies, départements, régions)
et les hôpitaux publics emploient au moins un quart des salariés. Elle se tait quand cette famille réunit surtout d'autres métiers : celle des juristes compte aussi
les avocats. Ces deux parts viennent des <a href="https://dares.travail-emploi.gouv.fr/donnees/les-portraits-statistiques-des-metiers" target="_blank" rel="noopener">portraits
statistiques des métiers</a> de la Dares (2023-2025).</p>
<p>Nous comparons la moyenne des douze derniers mois à celle de 2019. Mais le lissage étale la chute de 2020, due au
Covid : dans ces séries, elle apparaît dès la fin de 2019. Nous comptons donc 2019 de trois façons : ses 6, 9 ou 12 premiers mois. Nous donnons d'abord un mot, puis des chiffres arrondis à 5 points.
« À peu près autant » veut dire 10 % d'écart au plus. « Nettement » veut dire 30 % d'écart ou plus. Sous 3 000 salariés de moins de 30 ans, nous disons que le chiffre est fragile.</p>
<p>Nous avons contrôlé cette lecture sur de grands groupes de salariés, avec les nombres d'embauches non lissés. Les neuf premiers mois donnent
un résultat très proche : 2 points d'écart au plus. Les six premiers le sous-estiment d'environ 3 points, l'année entière le surestime d'environ 4 points. La source ne permet
pas ce contrôle profession par profession. Nous gardons donc une fourchette, et elle ne mesure pas toutes les
incertitudes.</p>
<p>Quand 2019 bouge trop, la page ne donne aucun chiffre. C'est le cas des serveurs, des commis de cuisine et des chefs de partie. Elle n'en
donne pas non plus quand un métier recrute surtout par concours ou en contrats courts, ou s'exerce surtout à son compte. C'est aussi le cas quand la
source ne publie pas de chiffre propre au métier, ou ne compte pas ses employeurs.</p>
<p>Le détail donne aussi l'écart avec novembre 2022 : c'est le mois de référence choisi par le LIFT. Depuis cette date, les embauches
de jeunes ont baissé d'au moins 15 % dans la plupart des professions que cette source publie. La page le rappelle à côté d'une baisse. Une IA a cherché la profession de l'Insee
la plus proche de chaque métier. D'autres lectures par IA ont vérifié ce choix. Quand la profession n'est pas sûre, la page ne donne aucun chiffre.</p>
<p>Cette lecture date du 28 décembre 2026. Avant, la page montrait souvent les embauches d'une autre profession que celle du métier.</p>
<p>Ce chiffre n'entre pas dans le score. Il décrit le passé récent : ce n'est pas une prévision. Rien ne prouve que l'IA explique ces
évolutions.</p>
{formule_html()}
{arbitrage_html()}
{etudes_html()}
{diagnostics_html()}
{indices_html()}
{facteur_html()}
{regle38_html()}
{emprunts_html()}
{v8_html()}
{socle_html()}
{echelle_html()}
{echelle13_html()}
{echelle14_html()}
{t1p_html()}
{t1o_html()}
{t1r_html()}
{t4_html()}
{v16_html()}
{demande_offre_html()}
{observee_html()}
<h2>Dans « Mes vœux »</h2>
<p>Chaque vœu montre côte à côte sa zone pour votre profil et le message de robustesse de sa formation. Les deux ne sont jamais réunis en une
seule note : l'une parle de l'admission, l'autre des métiers d'après.</p>
<h2>Dans la recherche</h2>
<p>La robustesse n'apparaît pas dans la recherche de formations : ni sur les cartes, ni en filtre, ni pour trier la liste. Elle ne compte
pas non plus dans le Plan B.</p>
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


# « version observée » (pre-registration v48): the stability test S1, read from the file written once; every sentence follows it
OBS_GROUPES = {"licence": "Licences (chiffre des sortants de licence)", "licence_master": "Licences, chiffre « avec un master de "
               "l'université »", "ecoles": "Écoles d'ingénieurs et de commerce", "bts": "BTS (cumuls InserJeunes qui ne se recoupent pas)",
               "but": "BUT"}


def observee_html() -> str:
    from . import observee as OBV
    r = OBV.resultat()
    if not r:
        return ""
    rows = []
    for g, lab in OBS_GROUPES.items():
        v = r["groupes"].get(g) or {}
        if not v.get("n"):
            res = "non testé : une seule promotion publiée" if g == "but" else "non concluant"
            rows.append(f"<tr><td>{esc(lab)}</td><td class=\"num\">0</td><td class=\"num\">—</td><td class=\"num\">—</td><td>{res}</td></tr>")
            continue
        res = "réussi : chiffre publié seul" if v["reussi"] else "raté : les deux chiffres comparés sont affichés" if g == "bts" else "raté : les deux dernières promotions sont affichées"
        rows.append(f"<tr><td>{esc(lab)}</td><td class=\"num\">{nb(v['n'])}</td><td class=\"num\">{fr(100 * v['part_proche'], 1)} %</td>"
                    f"<td class=\"num\">{fr(100 * v['part_loin'], 1)} %</td><td>{res}</td></tr>")
    ij = r.get("inserjeunes") or {}
    return f"""<h2>Sur la fiche formation : ce que les anciens élèves sont devenus</h2>
<p>La fiche formation montre, sans aucune classe, la part des sortants en emploi stable (en emploi salarié pour un BTS) et la
part qui va au bout. L'emploi stable est calculé par SupCompass à partir des taux publiés par InserSup. Un chiffre publié n'est affiché seul que si son groupe a passé le test S1 du pré-enregistrement 48. Le
test compare chaque chiffre à celui de la promotion publiée juste avant, avec les mêmes règles et le même horizon. Au moins
{pct(OBV.S1_PART_PROCHE)} des formations doivent bouger de {fr(OBV.S1_PROCHE, 0)} points au plus. Au plus
{pct(OBV.S1_PART_LOIN)} peuvent bouger de plus de {fr(OBV.S1_LOIN, 0)} points. Il faut au moins {nb(OBV.S1_MIN)} formations
testées. Le test a été calculé une seule fois. Pour les BTS, les sortants
{esc((ij.get("affiche") or "").replace("cumul ", ""))} sont comparés à ceux de {esc((ij.get("precedent") or "").replace("cumul ", ""))}.</p>
<div class="scroll" tabindex="0" role="region" aria-label="Test de stabilité S1 par groupe"><table><tr><th>Groupe</th><th class="num">Testées</th><th class="num">À 10 points près</th>
<th class="num">À plus de 20 points</th><th>Résultat</th></tr>{"".join(rows)}</table></div>
<p class="muted small">Un premier calcul lisait le cumul précédent d'un BTS à 24 mois au lieu des 12 mois affichés. Il est gardé
à part avec son empreinte (<code class="empreinte">{esc(OBV.EMPREINTE_FAUTIF)}</code>) ; seul le groupe des BTS a changé. Les
chiffres estimés sont toujours des fourchettes : leur couverture a été mesurée par les pré-enregistrements 12 à 14.</p>{_licence_v49()}"""


def _licence_v49() -> str:
    """Pre-registration v49: a licence's estimate refit on its leavers alone; every figure read from the file written once."""
    from . import observee as OBV
    r = OBV.licence_resultat()
    if not r:
        return ""
    t = r["test"]
    if r["regle"] == "C_sortants":
        verdict = (f"Le modèle a passé son test : {fr(100 * t['couv80'], 1)} % des licences testées tombent dans leur fourchette à "
                   f"80 % et {fr(100 * t['couv50'], 1)} % dans celle à 50 %. Son erreur moyenne est de {fr(t['eam'], 1)} points, "
                   f"contre {fr(t['eam_naive'], 1)} pour la médiane seule.")
    else:
        verdict = "Le modèle n'a pas passé son test : ces licences lisent le repère national du Céreq corrigé, avec sa fourchette."
    return f"""<p>Pour une licence sans chiffre publié, la fourchette vient d'un modèle appris sur les licences qui en ont un. Le
pré-enregistrement 49 l'a refait sur les seuls sortants de licence, sans les diplômés de master. Il porte sur
{nb(r['cibles'])} licences et a été calculé une seule fois sur {nb(r['unites'])} licences avec chiffre publié. {verdict}</p>"""


# modules 3.3 and 3.4 (pre-registrations v27, v28, v29): read from the file scripts/demande_offre_calcul.py writes once, every
# sentence follows it; no 2035 projection while the version-2 gate is closed; nothing a student reads uses it
DO_TYPES = {"BTS": "BTS", "BUT": "BUT", "Licence": "Licence", "Licence_Las": "Licence accès santé (L.AS)", "PASS": "PASS",
            "CPGE": "Prépas (CPGE)", "Ecole d'Ingénieur": "Écoles d'ingénieurs", "Ecole de Commerce": "Écoles de commerce",
            "IFSI": "Instituts infirmiers (IFSI)", "EFTS": "Formations sociales (EFTS)", "Autre formation": "Autres formations",
            "master": "Masters (MonMaster)"}
# v55 2: the classified diploma types of the projection's per-type table (the filière names above plus the classified ones)
PJ_TYPES = {**DO_TYPES, "BPJEPS_CS": "BPJEPS et certificats de spécialisation", "DCG": "DCG",
            "DE_paramedical": "Diplômes d'État paramédicaux", "DTS": "DTS", "FCIL": "FCIL",
            "autre": "Autres diplômes", "autre_sans_duree": "Autres diplômes (durée lue sur la fiche : DN MADE…)",
            "ecole": "Écoles (autres)", "licence professionnelle": "Licences professionnelles",
            "orthophonie": "Orthophonie", "preparatoire": "Années préparatoires"}
DO_SOURCES = {"type": "son propre calcul", "commune": "le calcul commun, écart-type doublé",
              "instrument faible": "aucun calcul utilisable : loi uniforme"}


def tension_niveau_phrase() -> str:
    """v40: one sentence on the tension level, read from the stored file (never typed)."""
    t = DO.stored_niveau()
    if not t:
        return ("Le niveau de tension de chaque famille n'est pas encore calculé : seule sa variation depuis 2025 le "
                "sera.")
    if not t["publie"]:
        return ("Le niveau de tension lu dans l'API de France Travail ne suit pas assez le classement de la Dares : il "
                "n'est pas retenu, seule la variation depuis 2025 sera calculée.")
    return ("Le niveau de tension de chaque famille en " + str(t["annee"]) + " vient de l'API de France Travail "
            "(pré-enregistrement 40, détail plus bas).")


def tension_niveau_html() -> str:
    """v40: the tension level per family, every figure read from the stored file."""
    t = DO.stored_niveau()
    if not t:
        return ""
    d = t["droite"]
    noms = {c: v["famille"] for c, v in RBA.familles().items()}
    sans = ", ".join(f"{esc(noms.get(c, c))} ({esc(c)})" for c in t["sans_code"])
    accord = (f"L'API classe les métiers dans un ordre proche de celui de la Dares : corrélation de rang de "
              f"{fr(d['spearman'], 2)} sur {nb(d['n'])} métiers publiés.")
    if t["publie"]:
        verdict = f"{accord} Le seuil fixé avant le calcul est {fr(t['seuil_accord'], 1)} : le niveau est retenu."
        echelle = (f"<p>Les deux sources n'ont pas la même échelle. Une droite ajustée sur ces {nb(d['n'])} métiers passe de "
                   f"l'une à l'autre : niveau = {fr(d['alpha'], 3)} + {fr(d['beta'], 2)} × valeur de l'API "
                   f"(R² {fr(d['r2'], 2)}).</p>")
    else:
        verdict = f"{accord} C'est sous le seuil fixé avant le calcul ({fr(t['seuil_accord'], 1)}) : aucun niveau n'est retenu."
        echelle = ""
    vals = sorted(t["niveau"].values())
    etendue = (f" Les niveaux vont de {fr(vals[0], 2)} à {fr(vals[-1], 2)} sur l'échelle de la Dares." if vals else "")
    return f"""<details class="more-card"><summary>Le niveau de tension de chaque famille (pré-enregistrement 40)</summary>
<p>La tension vient de l'indicateur principal de France Travail, servi par son API « Marché du travail » pour chaque fiche métier
(année {t["annee"]}). Seules les fiches de la table officielle de la Dares sont lues ({nb(t["codes_lus"])} fiches) ; les fiches
ajoutées par la réforme du répertoire (ROME 4.0) ne le sont pas : aucune table officielle ne les rattache. Le niveau d'une famille est la moyenne simple de ses
fiches.</p>
<p>{verdict}</p>{echelle}
<p>{nb(len(t["niveau"]) if t["publie"] else len(t["brut"]))} familles ont un niveau mesuré.{etendue} Sans mesure : {sans}. France
Travail ne mesure pas ces métiers de la fonction publique, qui recrutent par concours. Ce calcul a été fait après avoir lu les
données : il reste exploratoire.</p>{imputees_html()}
</details>"""


def imputees_html() -> str:
    """v41: the families nobody measures, their median value and its spread, read from `niveaux_complets`; a family v42
    measures in the concours is no longer said neutral (v42 section 4)."""
    c = DO.niveaux_complets()
    if not c or not c["imputees"]:
        return ""
    v42 = RCO.niveaux_publies()
    reste = [f for f in sorted(c["imputees"]) if f not in v42]
    v41 = (f"la médiane des familles mesurées ({fr(c['mediane'], 2)}), avec pour incertitude leur écart-type "
           f"({fr(c['ecart_type'], 2)}), confiance faible")
    if not reste:
        return (f"<p>Le pré-enregistrement 41 leur donnait une valeur neutre, non mesurée : {v41}. Le pré-enregistrement 42 "
                f"la remplace par un niveau lu dans les concours (ci-dessous).</p>{concours_html()}")
    noms = {k: v["famille"] for k, v in RBA.familles().items()}
    liste = ", ".join(f"{esc(noms.get(f, f))} ({esc(f)})" for f in reste)
    return (f"<p>Ces familles reçoivent une valeur neutre, non mesurée : {v41} (pré-enregistrement 41). C'est encore le cas "
            f"de : {liste}.</p>{concours_html()}")


def concours_html() -> str:
    """v42: the public-service families' tension read in the DGAFP concours, every figure read from the frozen result."""
    r = RCO.stored()
    if not r:
        return ""
    cal = r["calage"]
    noms = {k: v["famille"] for k, v in RBA.familles().items()}
    p = r["poids"]
    out = (f"<p>Ces familles recrutent par concours. Le pré-enregistrement 42 lit leur tension dans le rapport annuel 2026 de la "
           f"fonction publique (DGAFP), concours par concours. Le responsable du site a validé ligne par ligne le tableau des "
           f"concours lus. L'indice d'un concours mêle trois mesures : peu de candidats présents par poste ({pct(p['rarete'])}), des postes "
           f"non pourvus ({pct(p['non_pourvus'])}) et des inscrits absents ({pct(p['absenteisme'])}). Une famille prend la moyenne "
           f"de ses concours, pondérée par leurs postes.</p>")
    accord = (f"Des concours de {nb(cal['n'])} familles que France Travail mesure déjà servent de repères. Leur classement suit "
              f"celui de France Travail : corrélation de rang de {fr(cal['spearman'], 2)}")
    if cal["publie"]:
        out += (f"<p>{accord}, pour un seuil de {fr(cal['seuil_accord'], 1)} fixé avant le calcul. Une droite passe de l'indice "
                f"des concours à l'échelle de la Dares (R² {fr(cal['r2'], 2)}). Son écart-type résiduel, "
                f"{fr(cal['ecart_type'], 2)}, donne l'incertitude de chaque niveau.</p>")
        lignes = "".join(
            f'<tr><th scope="row" data-label="Famille">{esc(noms.get(f, f))} ({esc(f)})</th>'
            f'<td data-label="Niveau">{fr(v["niveau"], 2)}</td>'
            f'<td data-label="Concours">{nb(len(r["familles"][f]["concours"]))}</td>'
            f'<td data-label="Confiance">{esc(v["confiance"])}</td></tr>'
            for f, v in sorted(cal["niveaux"].items()))
        out += f"""<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Famille</th>
<th scope="col">Niveau</th><th scope="col">Concours lus</th><th scope="col">Confiance</th></tr></thead><tbody>{lignes}</tbody>
</table></div>
<p>La confiance est faible quand une famille ne repose que sur un seul concours. Les concours lus ne couvrent pas
{esc(r["non_couvert"])}.</p>"""
    else:
        out += (f"<p>{accord}. C'est sous le seuil fixé avant le calcul ({fr(cal['seuil_accord'], 1)}) ou avec trop peu de "
                f"familles : la valeur neutre reste.</p>")
    return out


def stock_lisse_html() -> str:
    """v43: the stock criterion read on the Dares employment smoothed over three years, beside v39's reading (exploratory)."""
    sl = DO.stored_stock_lisse()
    if not sl:
        return ""
    an = sorted(sl["parts"])
    rp = sl["reperes"]
    ta = rp["tendance_annees"]
    tol, seuil, fin = pct(sl["tolerance"]), pct(sl["seuil"]), an[-1]
    tient = [a for a in an if sl["parts"][a] >= sl["seuil"]]
    jusqu = (f" Il tient jusqu'en {tient[-1]}." if tient and tient == an[:len(tient)] and not sl["reussi"] else "")
    verdict = ("Réussi : le module de l'offre est accepté en lecture lissée, à titre exploratoire." if sl["reussi"]
               else "Raté : le module de l'offre reste non accepté.")
    lignes = "".join(f'<tr><th scope="row" data-label="Année">{a}</th><td data-label="Emploi d\'une année">{pct(sl["version_39"]["parts"][a])}</td>'
                     f'<td data-label="Emploi lissé">{pct(sl["parts"][a])}</td></tr>' for a in an)
    return f"""<p>L'emploi d'une famille vient d'un sondage : il bouge chaque année sans que l'emploi réel change d'autant. Le
pré-enregistrement 43 refait donc le critère du stock sur l'emploi lissé, moyenne des trois dernières années, au départ comme à
l'arrivée. L'équation et le seuil ne changent pas. Ces années avaient été lues avant : cette lecture est exploratoire.</p>
<p>En {fin}, {pct(sl["parts"][fin])} des familles restent à {tol} près de l'emploi lissé, pour {seuil} demandés (écart médian
{pct(sl["ecart_median_2024"])}).{jusqu} <strong>{verdict}</strong> Aucune autre fenêtre de lissage ne sera essayée sur ces années.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Année</th><th scope="col">Emploi d'une année
(version 39)</th><th scope="col">Emploi lissé (version 43)</th></tr></thead><tbody>{lignes}</tbody></table></div>
<p>Les deux repères refaits sur l'emploi lissé, à titre d'information : en {fin}, l'emploi lissé de {an[0]} gardé tel quel
laisse {pct(rp["emploi_initial"][fin])} des familles à {tol} près. La tendance {ta[0]}-{ta[1]} de chaque famille en laisse
{pct(rp["tendance_passee"][fin])}.</p>"""


def stock_m2022_html() -> str:
    """v44: the stock criterion fed by « Les métiers en 2022 » (the tested period's forecast), the three readings side by side."""
    sm = DO.stored_stock_m2022()
    if not sm:
        return ""
    ob, li, pr = sm["lectures"]["observe"], sm["lectures"]["lisse"], sm["precedentes"]
    an = sorted(ob["parts"])
    fin, tol, seuil = an[-1], pct(sm["tolerance"]), pct(sm["seuil"])
    verdict = ("Réussi : le module de l'offre est accepté, à titre exploratoire." if sm["reussi"]
               else "Raté : le module de l'offre reste non accepté.")
    lignes = "".join(f'<tr><th scope="row" data-label="Année">{a}</th><td data-label="Version 39">{pct(pr["version_39"][a])}</td>'
                     f'<td data-label="Version 43">{pct(pr["version_43"][a])}</td><td data-label="Version 44">{pct(ob["parts"][a])}</td></tr>'
                     for a in an)
    return f"""<p>Les deux lectures précédentes nourrissent le stock avec « Les métiers en 2030 », une prévision pour 2019-2030. Le
pré-enregistrement 44 le nourrit avec « Les métiers en 2022 », publié en 2015 pour la période testée (scénario central). Le seuil ne
change pas, et cette lecture reste exploratoire.</p>
<p>En {fin}, {pct(ob["parts"][fin])} des familles restent à {tol} près de l'emploi observé, pour {seuil} demandés (écart médian
{pct(ob["ecart_median_2024"])}). <strong>{verdict}</strong> Sur l'emploi lissé, la même reconstitution en garde
{pct(li["parts"][fin])}. Aucun autre scénario ni aucune autre règle ne sera essayé sur ces années.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Année</th><th scope="col">Version 39</th>
<th scope="col">Version 43 (lissé)</th><th scope="col">Version 44</th></tr></thead><tbody>{lignes}</tbody></table></div>"""


def stock_criteres_html() -> str:
    """v45: the stock judged against two simple methods (A) and on its drift (D); C and the earlier readings for information."""
    r = DO.stored_stock_criteres()
    if not r:
        return ""
    m, g, iv = r["module"], r["regles"], r["module"]["intervalles"]
    fin = str(r["annees"][1])
    oui = lambda ok: "réussi" if ok else "raté"
    lignes = []
    for cle, nom, mesure, inter, demande in (
            ("A1", "Meilleur que l'emploi de 2015 gardé", fr(m["R_P"]), f"{fr(iv['R_P'][0])} à {fr(iv['R_P'][1])}",
             "borne haute sous 1"),
            ("A2", "Pas nettement pire que la tendance passée", fr(m["R_T"]), f"{fr(iv['R_T'][0])} à {fr(iv['R_T'][1])}",
             f"borne haute au plus {fr(g['A2_marge'])}"),
            ("D1", f"Centré en {fin}", pct1(m["m_fin"]), f"{pct1(iv['m_fin'][0])} à {pct1(iv['m_fin'][1])}",
             f"au plus {pct(g['D1'])} d'écart"),
            ("D2", "Sans dérive au fil des ans", f"{fr(100 * m['pente'])} point par an",
             f"{fr(100 * iv['pente'][0])} à {fr(100 * iv['pente'][1])}", f"au plus {fr(100 * g['D2'], 0)} point, zéro compris")):
        lignes.append(f'<tr><th scope="row" data-label="Règle">{cle}. {esc(nom)}</th><td data-label="Mesuré">{mesure}</td>'
                      f'<td data-label="Intervalle à 90 %">{inter}</td><td data-label="Demandé">{demande}</td>'
                      f'<td data-label="Verdict">{oui(m["regles"][cle])}</td></tr>')
    verdict = ("Réussi : le critère du stock est atteint, à titre exploratoire." if r["reussi"]
               else "Raté : le module de l'offre reste non accepté.")
    info = " ; ".join(f"version {k.split('_')[1]}, {', '.join(c for c, ok in v['regles'].items() if ok) or 'aucune'}"
                      for k, v in sorted(r["information"].items()))
    C = m["C"]
    conf = ("Le vrai jugement se fera sur la première année publiée après " + fin + ", avec les mêmes règles et la graine 2028."
            if not DO.STOCK_CONFIRMATOIRE.exists() else "Le jugement confirmatoire est publié dans son propre fichier.")
    return f"""<p>Le pré-enregistrement 45 change la règle qui décide, à la demande du propriétaire, après avoir vu ces résultats. Le stock
est comparé à deux méthodes simples : garder l'emploi de 2015, ou prolonger la tendance de 2005 à 2015.</p>
<p>De 2016 à {fin}, l'erreur moyenne pondérée par l'emploi vaut {fr(m["scores"]["module"], 3)} pour le module,
{fr(m["scores"]["P"], 3)} pour l'emploi gardé et {fr(m["scores"]["T"], 3)} pour la tendance (en logarithme). Les intervalles tirent
{nb(r["tirages"])} fois les domaines de métiers (graine {r["graine"]}).</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Règle</th><th scope="col">Mesuré</th>
<th scope="col">Intervalle à 90 %</th><th scope="col">Demandé</th><th scope="col">Verdict</th></tr></thead><tbody>{"".join(lignes)}</tbody></table></div>
<p><strong>{verdict}</strong> Cette lecture reste exploratoire. {conf}</p>
<p>Part de l'emploi de {fin} dans les familles à {pct(g["tolerance_C"])} près : {pct(C["module"][fin])} pour le module,
{pct(C["P"][fin])} pour l'emploi gardé, {pct(C["T"][fin])} pour la tendance. Règles atteintes par les autres lectures, à titre d'information : {info}.</p>"""


def stock_v46_html() -> str:
    """v46 section 2: the combined stock (half v39's reconstitution, half the trend, in logarithm) judged by v45's rules."""
    r = DO.stored_stock_v46()
    if not r:
        return ""
    m, g, iv = r["module"], r["regles"], r["module"]["intervalles"]
    fin = str(r["annees"][1])
    etat = lambda ok: "réussi" if ok else "raté"
    lignes = []
    for cle, nom, mesure, inter, demande in (
            ("A1", "Meilleur que l'emploi de 2015 gardé", fr(m["R_P"]), f"{fr(iv['R_P'][0])} à {fr(iv['R_P'][1])}",
             "borne haute sous 1"),
            ("A2", "Pas nettement pire que la tendance passée", fr(m["R_T"]), f"{fr(iv['R_T'][0])} à {fr(iv['R_T'][1])}",
             f"borne haute au plus {fr(g['A2_marge'])}"),
            ("D1", f"Centré en {fin}", pct1(m["m_fin"]), f"{pct1(iv['m_fin'][0])} à {pct1(iv['m_fin'][1])}",
             f"au plus {pct(g['D1'])} d'écart"),
            ("D2", "Sans dérive au fil des ans", f"{fr(100 * m['pente'])} point par an",
             f"{fr(100 * iv['pente'][0])} à {fr(100 * iv['pente'][1])}", f"au plus {fr(100 * g['D2'], 0)} point, zéro compris")):
        lignes.append(f'<tr><th scope="row" data-label="Règle">{cle}. {esc(nom)}</th><td data-label="Mesuré">{mesure}</td>'
                      f'<td data-label="Intervalle à 90 %">{inter}</td><td data-label="Demandé">{demande}</td>'
                      f'<td data-label="Verdict">{etat(m["regles"][cle])}</td></tr>')
    rates = [c for c, ok in m["regles"].items() if not ok]
    verdict = ("Réussi : le critère du stock est atteint par le stock combiné, à titre exploratoire." if r["reussi"]
               else f"Raté ({', '.join(rates)}) : le module de l'offre reste non accepté.")
    mieux = "fait mieux" if m["scores"]["module"] < m["scores"]["T"] else "ne fait pas mieux"
    conf = ("Le vrai jugement se fera sur la première année publiée après " + fin + ", avec les mêmes règles et la graine 2028."
            if not DO.STOCK_V46_CONF.exists() else "Le jugement confirmatoire est publié dans son propre fichier.")
    return f"""<p>Le pré-enregistrement 46 prend un autre stock : la moyenne, à parts égales et en logarithme, de l'addition des flux et
de la tendance passée. Il garde les règles du pré-enregistrement 45 telles quelles.</p>
<p>De 2016 à {fin}, l'erreur moyenne pondérée vaut {fr(m["scores"]["module"], 3)} pour ce stock combiné,
{fr(m["scores"]["P"], 3)} pour l'emploi gardé et {fr(m["scores"]["T"], 3)} pour la tendance. Il {mieux} que la tendance seule.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Règle</th><th scope="col">Mesuré</th>
<th scope="col">Intervalle à 90 %</th><th scope="col">Demandé</th><th scope="col">Verdict</th></tr></thead><tbody>{"".join(lignes)}</tbody></table></div>
<p><strong>{verdict}</strong> Cette lecture reste exploratoire. La règle A2 était atteinte d'avance : la borne de la combinaison
ne pouvait pas dépasser {fr(r["borne_A2_construction"])}. {conf}</p>
<p>Part de l'emploi de {fin} dans les familles à {pct(g["tolerance_C"])} près : {pct(m["C"]["module"][fin])} pour le stock combiné.</p>"""


def pont_v47_html() -> str:
    """v47: the employment bridge anchored on « Les métiers en 2022 », its adoption against « Les métiers en 2030 », v46 redone."""
    r = DO.stored_pont_v47()
    if not r:
        return ""
    a, v = r["adoption"], r["adoption_v28"]
    sous = lambda x: f'{len(x["sous_plancher"])} famille{"s" if len(x["sous_plancher"]) > 1 else ""}' if x["sous_plancher"] else "aucune"
    lignes = "".join(
        f'<tr><th scope="row" data-label="Calcul">{nom}</th><td data-label="Écart médian">{pct1(x["mediane"]).lstrip("+")}</td>'
        f'<td data-label="À 10 % près">{pct(x["part_10"])}</td><td data-label="Sous la moitié">{esc(sous(x))}</td></tr>'
        for nom, x in (("Ancien calcul (version 28)", v), ("Nouveau calcul (version 47)", a)))
    adopte = a["adopte"]
    out = f"""<p>Le pré-enregistrement 47 corrige le passage de l'emploi de la Dares aux 81 familles. Le calcul retrouve aussi l'emploi
de chaque famille publié dans « Les métiers en 2022 ».</p>
<p>Il est jugé sur l'emploi de {a["annee"]} publié dans « Les métiers en 2030 », que le calcul n'utilise pas.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Calcul</th><th scope="col">Écart médian</th>
<th scope="col">À 10 % près</th><th scope="col">Sous la moitié</th></tr></thead><tbody>{lignes}</tbody></table></div>
<p><strong>{"Adopté" if adopte else "Non adopté"} :</strong> {"le nouveau calcul remplace l'ancien pour le stock."
            if adopte else "l'ancien calcul reste en place."}</p>"""
    err = DO.stored_pont_v47_erreur()
    if err and r.get("premier_calcul"):
        out += f"""<p>Un premier calcul avait pris par erreur l'emploi prévu pour 2022 au lieu de celui de 2010-2012. Il donnait
un écart médian de {pct1(err["adoption"]["mediane"]).lstrip("+")}. Il a été refait une fois, comme le texte le demande.</p>"""
    l = r.get("lecture_v46")
    if adopte and l:
        m, g = l["module"], l["regles"]
        rates = [c for c, ok in m["regles"].items() if not ok]
        iv = m["intervalles"]["pente"]
        verdict = ("Réussi : le module de l'offre est accepté, à titre exploratoire." if l["reussi"]
                   else f"Raté ({', '.join(rates)}) : le module de l'offre reste non accepté.")
        out += f"""<p>Le stock combiné du pré-enregistrement 46 est relu une fois sur ce calcul. Son erreur moyenne vaut
{fr(m["scores"]["module"], 3)}, contre {fr(m["scores"]["T"], 3)} pour la tendance seule.</p>
<p>La dérive vaut {fr(100 * m["pente"])} point par an, entre {fr(100 * iv[0])} et {fr(100 * iv[1])} à 90 %. La règle demande
au plus {fr(100 * g["D2"], 0)} point, zéro compris.</p>
<p><strong>{verdict}</strong> Cette lecture reste exploratoire.</p>"""
    return out


def pct1(x: float) -> str:
    """A signed share with one decimal (v45's median errors)."""
    return f"{100 * x:+.1f} %".replace(".", ",").replace("-", "\u2212")


def demande_offre_html() -> str:
    out = """<h3>La demande et l'offre de 2025 à 2035 (modules 3.3 et 3.4, en préparation)</h3>
<p>Ces deux modules décrivent l'avenir de chaque famille de métiers : l'emploi (la demande) et les diplômés qui arrivent (l'offre).
Les pré-enregistrements 27, 28 et 29 ont fixé chaque règle avant le calcul.</p>"""
    r = DO.stored()
    if not r:
        return out + "<p>Le premier calcul n'est pas encore fait : il sera publié ici.</p>"
    unknown = [t for t in r["rho_c"]["lois"] if t not in DO_TYPES and not t.startswith("_")]
    if unknown:
        raise ValueError(f"modules 3.3-3.4: type without a name: {unknown}")
    c = r["controles_prealables"]
    k = r["criteres"]
    porte = "ouverte" if r["porte_ouverte"] else "fermée"
    out += f"""<p>La porte de la version 2 est <strong>{porte}</strong>. {"Aucune projection jusqu'en 2035 n'est donc calculée : seuls les réglages, les contrôles et les critères qui ne projettent rien le sont." if not r["porte_ouverte"] else ""}</p>"""
    lignes = []
    for nom, part, seuil, ok in (
            ("Emploi sur cinq ans entre −35 % et +35 %, de 2026 à 2030", c["emploi"]["parts"]["2026-2030"], c["emploi"]["seuil"], None),
            ("Emploi sur cinq ans entre −35 % et +35 %, de 2031 à 2035", c["emploi"]["parts"]["2031-2035"], c["emploi"]["seuil"], None),
            ("Choc de l'IA entre −15 % et +15 %", c["ia"]["part"], c["ia"]["seuil"], c["ia"]["reussi"]),
            ("Boucle stable (rayon spectral sous 1)", c["rayon"]["part"], c["rayon"]["seuil"], c["rayon"]["reussi"])):
        ok = part >= seuil if ok is None else ok
        lignes.append(f'<tr><th scope="row" data-label="Contrôle">{esc(nom)}</th><td data-label="Mesuré">{pct(part)}</td>'
                      f'<td data-label="Demandé">au moins {pct(seuil)}</td><td data-label="Verdict">{"réussi" if ok else "raté"}</td></tr>')
    out += f"""<p>Les trois contrôles préalables tirent {nb(c["tirages"])} fois les seules lois de départ (graine {r["graine"]}).
Ils sont <strong>{"réussis" if c["reussis"] else "ratés"}</strong>.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Contrôle</th><th scope="col">Mesuré</th>
<th scope="col">Demandé</th><th scope="col">Verdict</th></tr></thead><tbody>{"".join(lignes)}</tbody></table></div>"""
    st = k["stock"]
    an = sorted(st["parts"])
    out += f"""<p>Les critères qui ne projettent rien :</p><ul>
<li>L'effet de l'IA d'une famille, comparé à la moyenne, est bien nul en moyenne : le plus grand écart vaut
{fr(c["esperance_lambda"]["max_z"], 1)} fois son erreur de Monte-Carlo, pour 3 au plus.
{"Réussi." if k["esperance_lambda"]["reussi"] else "Raté : le calcul est faux."}</li>
<li>Les tests sur le passé (T1) ne sont pas ratés : {", ".join(sorted({esc(v) for v in k["t1"]["verdicts"].values()}))}.
{"Réussi." if k["t1"]["reussi"] else "Raté."}</li>
<li>Aucun diplômé compté deux fois. {"Réussi." if k["double_compte"]["reussi"] else "Raté."}</li>
<li>Le stock est refait de {an[0]} à {an[-1]} {"avec les postes à pourvoir publiés" if "reperes" in st else "avec les débutants publiés"}. Il doit rester à {pct(st["tolerance"])} près de l'emploi
observé pour au moins {pct(st["seuil"])} des familles, chaque année. En {an[-1]}, {pct(st["parts"][an[-1]])} des familles y sont
(écart médian {pct(st["ecart_median_2024"])}). <strong>{"Réussi." if st["reussi"] else "Raté : le module de l'offre n'est pas accepté."}</strong></li>
</ul>"""
    tient = [a for a in an if st["parts"][a] >= st["seuil"]]
    if not st["reussi"]:
        jusqu = (f"Il tient jusqu'en {tient[-1]}, puis la part des familles à {pct(st['tolerance'])} près baisse chaque année. "
                 if tient and tient == an[:len(tient)] else "")
        out += f"""<p>{jusqu}La règle ne change pas au vu de ce résultat : une correction sera une nouvelle version, et le module
de l'offre ne servira à aucune projection tant qu'il n'est pas accepté.</p>"""
    rp = st.get("reperes")
    if rp:
        ta = rp["tendance_annees"]
        out += f"""<p>Deux repères simples, à titre d'information seulement : ils n'entrent dans aucun verdict. En {an[-1]},
l'emploi de {an[0]} gardé tel quel laisse {pct(rp["emploi_initial"][an[-1]])} des familles à {pct(st["tolerance"])} près. La
tendance {ta[0]}-{ta[1]} de chaque famille en laisse {pct(rp["tendance_passee"][an[-1]])}. Ces années ont été lues avant le
pré-enregistrement 39 : cette comparaison est exploratoire.</p>"""
    out += stock_lisse_html()
    out += stock_m2022_html()
    out += stock_criteres_html()
    out += stock_v46_html()
    out += pont_v47_html()
    if r.get("preenregistrement", {}).get("version") in ("30", "31", "32", "33", "34", "35", "36", "37", "39") and DO.RESULTAT_FAUTIF.exists():
        out += f"""<p>Un premier calcul, le 14 décembre 2026, ajoutait les débutants en milliers à un emploi compté en personnes. Il
est gardé à part avec son empreinte (<code class="empreinte">{esc(DO.EMPREINTE_FAUTIF)}</code>) ; le pré-enregistrement 30 corrige
l'unité, et seul le critère du stock a changé.</p>"""
    if r.get("preenregistrement", {}).get("version") in ("31", "32", "33", "34", "35", "36", "37", "39") and DO.RESULTAT_FAUTIF_V30.exists():
        out += f"""<p>Le deuxième calcul, celui du pré-enregistrement 30, avait deux erreurs de code trouvées à la relecture. Le bruit
des candidatures était mesuré avec le centre de la loi de la persistance au lieu de sa moyenne. La part de chaque famille de
métiers ne comptait pas chaque code de métier à part égale. Il est gardé à part avec son empreinte
(<code class="empreinte">{esc(DO.EMPREINTE_FAUTIF_V30)}</code>) ; le pré-enregistrement 31 corrige les deux, et seuls le bruit des
candidatures et ces parts ont changé.</p>"""
    if r.get("preenregistrement", {}).get("version") in ("32", "33", "34", "35", "36", "37", "39") and DO.RESULTAT_FAUTIF_V31.exists():
        out += f"""<p>Le troisième calcul, celui du pré-enregistrement 31, donnait à chaque école d'ingénieurs ou de commerce la part
nationale de diplômés qui poursuivent leurs études. Il le faisait même quand l'école publie la sienne. Il est gardé à part avec son
empreinte (<code class="empreinte">{esc(DO.EMPREINTE_FAUTIF_V31)}</code>) ; le pré-enregistrement 32 corrige la lecture. Seuls cette
part et le nombre de diplômés qui en découle ont changé.</p>"""
    if r.get("preenregistrement", {}).get("version") in ("33", "34", "35", "36", "37", "39") and DO.RESULTAT_ARRETE_V32.exists():
        out += f"""<p>Le quatrième calcul, celui du pré-enregistrement 32, s'est arrêté de lui-même : un master changeait aussi, alors que seule la poursuite d'études des
écoles devait changer. La cause : 26 masters ont changé d'intitulé d'une année à l'autre, et le code gardait le dernier lu, dans un
ordre qui n'était pas fixé. Il est gardé à part avec son empreinte (<code class="empreinte">{esc(DO.EMPREINTE_ARRETE_V32)}</code>) ;
le pré-enregistrement 33 prend l'intitulé de la session la plus récente.</p>"""
    if r.get("preenregistrement", {}).get("version") in ("34", "35", "36", "37", "39") and DO.RESULTAT_FAUTIF_V33.exists():
        out += f"""<p>Le cinquième calcul, celui du pré-enregistrement 33, lisait une capacité publiée à zéro comme une capacité
absente, donc sans limite : deux formations (un BPJEPS et un BTS) gardaient des diplômés sortants. Il est gardé à part avec son
empreinte (<code class="empreinte">{esc(DO.EMPREINTE_FAUTIF_V33)}</code>) ; le pré-enregistrement 34 corrige la lecture, et seuls
les sortants de ces deux types ont changé.</p>"""
    if r.get("preenregistrement", {}).get("version") in ("35", "36", "37", "39") and DO.RESULTAT_FAUTIF_V34.exists():
        out += f"""<p>Le sixième calcul, celui du pré-enregistrement 34, sautait une dernière campagne publiée avec zéro candidat et
lisait celle d'avant : trois formations Parcoursup et des masters gardaient des diplômés sortants. Il est gardé à part avec son
empreinte (<code class="empreinte">{esc(DO.EMPREINTE_FAUTIF_V34)}</code>) ; le pré-enregistrement 35 lit la dernière campagne, zéro
compris, et seuls les sortants par type ont changé.</p>"""
    if r.get("preenregistrement", {}).get("version") in ("36", "37", "39") and DO.RESULTAT_FAUTIF_V35.exists():
        out += f"""<p>Le septième calcul, celui du pré-enregistrement 35, retirait les lignes Inserjeunes au taux masqué avant de
vérifier qu'un BTS n'avait qu'une ligne. Ainsi, 135 BTS prenaient le taux de poursuite d'une ligne qui n'était pas la seule. Il
est gardé à part avec son empreinte (<code class="empreinte">{esc(DO.EMPREINTE_FAUTIF_V35)}</code>).</p>"""
    if r.get("preenregistrement", {}).get("version") in ("37", "39") and DO.RESULTAT_ARRETE_V36.exists():
        out += f"""<p>Le huitième calcul, celui du pré-enregistrement 36, compte toutes les lignes, masquées comprises. Il s'est
arrêté de lui-même : le décompte des BTS par source de leur taux bougeait aussi, ce que sa liste n'avait pas nommé. Il est gardé à
part avec son empreinte (<code class="empreinte">{esc(DO.EMPREINTE_ARRETE_V36)}</code>). Le pré-enregistrement 37 ajoute ce
décompte à la liste ; le calcul refait ne diffère du huitième que par son numéro de version.</p>"""
    if r.get("preenregistrement", {}).get("version") == "39" and DO.RESULTAT_V37.exists():
        out += f"""<p>Le calcul du pré-enregistrement 37 suivait la règle du stock de la version 28 : seuls les débutants y
entraient. Or ils ne remplacent qu'une partie des départs, et le stock calculé baissait quand l'emploi observé montait. Le
pré-enregistrement 39 fait entrer tous les postes à pourvoir publiés. Le calcul 37 est gardé à part avec son empreinte
(<code class="empreinte">{esc(DO.EMPREINTE_V37)}</code>) ; seul le critère du stock a changé.</p>"""
    h = r["h"]
    rl = r["rho_c"]
    lignes = []
    for t in sorted(t for t in rl["lois"] if not t.startswith("_")):
        e = rl["par_type"].get(t)
        loi = rl["lois"][t]
        est = (f"{fr(e['rho'], 2)} (F = {fr(e['F'], 1)}, {nb(e['n'])} formations)" if e else "—")
        u = r["upsilon"].get(t)
        lignes.append(f'<tr><th scope="row" data-label="Type">{esc(DO_TYPES[t])}</th><td data-label="Estimation">{est}</td>'
                      f'<td data-label="Loi retenue">{esc(DO_SOURCES.get(loi["source"], loi["source"]))}</td>'
                      f'<td data-label="Moyenne de la loi">{fr(loi["esperance"], 2) if "esperance" in loi else "—"}</td>'
                      f'<td data-label="Bruit annuel">{fr(u["et"], 2) if u else "—"}</td></tr>')
    cm = rl["commune"]
    out += f"""<details class="more-card"><summary>Les réglages estimés</summary>
<p>Passage de l'emploi à la tension : {fr(h["h"], 2)} (erreur type {fr(h["se"], 2)}, {nb(h["n"])} couples domaine × année,
loi {esc(h["loi"])}). {tension_niveau_phrase()}</p>
<p>Bruit annuel de l'emploi : écart-type {fr(r["eta"]["et"], 3)}. Erreur de la croissance prévue, mesurée sur « Les métiers en 2020 » :
{fr(r["sigma_g"]["sigma_g"], 3)} par an.</p>
<p>Persistance des candidatures d'une année à l'autre, par type de formation. Un F sous {fr(DO.F_FAIBLE, 0)} veut dire que le
calcul est trop fragile. Le calcul commun donne {fr(cm["rho"], 2)} (F = {fr(cm["F"], 1)}){" : hors des bornes 0 à 0,99, sa loi tronquée reste presque plate" if not (0 <= cm["rho"] <= DO.RHO_C_BORNES[1]) else ""}.</p>
<div class="scroll"><table class="stack"><thead><tr class="stack-head"><th scope="col">Type</th><th scope="col">Estimation</th>
<th scope="col">Loi retenue</th><th scope="col">Moyenne de la loi</th><th scope="col">Bruit annuel</th></tr></thead>
<tbody>{"".join(lignes)}</tbody></table></div>
<p>La moyenne de la loi est celle de la loi tronquée entre 0 et 0,99. Le bruit annuel est l'écart-type de ce que la persistance
n'explique pas, mesuré avec cette moyenne.</p></details>"""
    out += tension_niveau_html()
    sl = [(t, v) for t, v in r["formations"]["par_type"].items() if v["tau"] is not None and v["part_sortants_sans_lien"]]
    out += f"""<p>Limites dites. Une formation sans fiche Onisep reliée n'envoie ses diplômés vers aucun métier : c'est le cas
de {nb(sum(v["sans_lien"] for _t, v in sl))} formations qui ont une sortie. MonMaster ne publie pas de capacité, la persistance
des masters vient du calcul commun, et la part qui va au bout des écoles vaut 1 faute de taux national.</p>"""
    return out
