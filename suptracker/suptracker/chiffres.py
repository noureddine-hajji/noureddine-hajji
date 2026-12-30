"""Owner, 2026-11-16: "Nos chiffres et ceux de Parcoursup", why SupCompass never gives a probability and how its figures differ
from what the Parcoursup fiche shows. One source for the page and the app, served like the trust pages (legal.py):
`/nos-chiffres` (indexable, readable without JavaScript) and `/api/page/nos-chiffres` (`#/info/nos-chiffres`).

What the fiche shows was read on the live fiches kept in data/rapports/live/fiches_live/ (2026-11-14): "Les chiffres
globaux d'accès à cette formation en <année>" (every candidate: applied, ranked, could receive a proposal, chose the
formation) and "En savoir plus sur l'accès à la formation selon mon profil" (lycéens de terminale only, by type of bac,
"pas comparables" with the first block, as the fiche itself says). The page says only that, and sends to the fiche.

Rules (scripts/redteam_langage.py, scripts/redteam_conformite.py): vouvoiement, short sentences, no jargon a student would not
know, never "chance" except to say the site does not give one, every string escaped, links inside the site only.
"""
from __future__ import annotations

import html
from datetime import date

from . import calendrier, config, kit

CHECKED = "16 novembre 2026"
FICHE_YEAR_SEEN = 2025        # the year the fiches read on CHECKED printed ("… d'accès à cette formation en 2025")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def fr_day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def nouvelle_campagne(cal: dict | None = None) -> str:
    """PR T9 (owner, 2026-12-03): what changes when the next campaign's fiches open. The opening date only when the official
    calendar prints it identically in every version (`calendrier`, else « à vérifier »); the fiche's year is the one read on the
    fiches (FICHE_YEAR_SEEN, one campaign before theirs), the site's from config.YEARS: never a typed year. The « selon mon profil »
    block is named as Parcoursup's own tool, our zones as our own reading, the fiche prevails."""
    try:
        cal = cal if cal is not None else calendrier.calendar()
    except Exception:                      # noqa: BLE001 - the page never fails for the calendar: the date is then « à vérifier »
        cal = {}
    camp = cal.get("campagne")
    ev = next((e for e in cal.get("evenements") or [] if e.get("key") == "carte"), None)
    latest = config.YEARS[-1]
    if not camp:
        return ""
    # audit 8 tenth pass (prof m6): read on 18 December, « ouvre » sounded out of date: the tense follows today's date
    ouverte = bool(ev and ev.get("debut") and str(ev["debut"])[:10] <= date.today().isoformat())
    when = (f"Depuis le {esc(fr_day(ev['debut']))}, la carte des formations {esc(camp)} est ouverte sur Parcoursup." if ouverte and ev.get("verifie")
            else f"Le {esc(fr_day(ev['debut']))}, Parcoursup ouvre la carte des formations {esc(camp)}."
            if ev and ev.get("verifie") and ev.get("debut") else
            f"La date d'ouverture de la carte des formations {esc(camp)} est à vérifier sur parcoursup.gouv.fr.")
    newer = (f"<p>Chaque fiche donne les chiffres de la campagne précédente : celles lues le {esc(CHECKED)} montraient ceux de "
             f"{esc(FICHE_YEAR_SEEN)}. Les fiches de la campagne {esc(camp)} montrent donc ceux de {esc(camp - 1)}.</p>"
             # audit 10, PR 12 (données F7): since 22 December the zones read the {camp - 1} rate first (journey.rates_next)
             f"<p>Nos zones lisent d'abord le taux d'accès de {esc(camp - 1)}, quand la fiche ou le rapport public de la formation le donne. "
             f"Sinon, elles lisent celui de {esc(latest)}, la dernière année publiée par le ministère. Les mentions des admis viennent toujours "
             f"du ministère : elles s'arrêtent à {esc(latest)}. Chaque chiffre est affiché avec son année.</p>"
             if camp - 1 > latest else "")
    return f"""<h2>Les fiches de la campagne {esc(camp)}</h2>
<p>{when}</p>
{newer}
<p>Sur la fiche, le bloc « selon mon profil » est un outil de Parcoursup. Il donne des chiffres pour votre type de bac, pour les
lycéens de terminale seulement.</p>
<p>Nos repères (sécurité, cible, ambitieux) sont calculés par SupCompass. Ils croisent deux chiffres : un taux d'accès et les mentions des
admis publiées par le ministère. Pour le taux d'accès, ils lisent souvent celui que ce bloc publie pour votre type de bac. Si les deux ne disent pas la même chose, la fiche fait foi.</p>
<p>Un repère fait exception : « Accès très ouvert », pour une licence non sélective de votre secteur. Il se lit sur le taux seul.</p>"""


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def rupture_ligne() -> str:
    """Sprint A3: the access rate's change of calculation, in one line (the campaign read from config.RUPTURES)."""
    ys = [y for y in config.RUPTURES.get("taux_acces_ens", ()) if min(config.YEARS) < y <= max(config.YEARS)]
    if not ys:
        return ""
    return (f"<li>Le taux d'accès officiel n'est plus calculé de la même façon depuis {max(ys)}. "
            f"SupCompass ne compare pas les taux de {max(ys)} à ceux d'avant.</li>\n")


def page() -> str:
    return f"""<h1>Nos chiffres et ceux de Parcoursup</h1>
<p>Sur la fiche de chaque formation, Parcoursup publie ses propres chiffres. SupCompass part des mêmes données publiques. Voici
ce qui est pareil, ce qui change, et pourquoi le site ne donne jamais de probabilité d'admission.</p>
<h2>Ce que montre la fiche Parcoursup</h2>
<ul>
<li>Les chiffres de l'année passée pour tous les candidats : combien ont postulé, combien ont été classés, combien ont pu
recevoir une proposition, combien ont choisi la formation.</li>
<li>Un bloc « accès à la formation selon mon profil ». Il ne compte que les lycéens de terminale, selon leur type de bac. La
fiche précise que ces chiffres ne se comparent pas avec ceux du premier bloc.</li>
</ul>
<h2>Pourquoi SupCompass ne donne pas de probabilité</h2>
<p>Les données publiques décrivent les admis des années passées. Elles ne disent rien de votre dossier : vos notes, les
appréciations de vos professeurs et votre projet ne sont dans aucun fichier public.</p>
<p>Un pourcentage « de chances » ferait croire à une précision qui n'existe pas. SupCompass montre donc des parts d'admis et
des repères : sécurité, cible ou ambitieux. Chaque chiffre dit d'où il vient. Un chiffre calculé par le site porte toujours la
mention « estimation ».</p>
<h2>Et le simulateur de Parcoursup ?</h2>
<p>{esc(kit.kit()["KIT_SIMULATEUR"])}</p>
<h2>Ce que SupCompass ajoute</h2>
<ul>
<li>Plusieurs années : les campagnes {config.years_a()} côte à côte, et une fourchette pour la prochaine campagne quand elle est disponible.</li>
<li>Le rapport public du jury, quand la formation l'a publié : les candidats de votre paire de spécialités, avec les
effectifs.</li>
<li>La grille d'analyse des candidatures de la fiche, réunie sur la page de la formation.</li>
<li>Ce qui aide à décider : un plan B, votre liste de vœux lue d'un coup, le coût de la vie sur place et les aides.</li>
</ul>
<h2>Si deux chiffres ne disent pas la même chose</h2>
<ul>
<li>Ils ne comptent pas toujours les mêmes personnes : tous les candidats, ou seulement les lycéens de terminale.</li>
<li>Ils ne portent pas toujours sur la même année. SupCompass indique l'année de chaque chiffre.</li>
<li>Le taux d'accès officiel est repris tel quel. Nos estimations sont signalées comme telles.</li>
<li>Le bloc « selon mon profil » de la fiche et nos repères ne sont pas calculés de la même façon.</li>
{rupture_ligne()}</ul>
{nouvelle_campagne()}
<p>En cas de doute, la fiche Parcoursup de la formation fait foi. Pour en parler à quelqu'un, voyez
<a href="/#/info/aide">Se faire aider</a>.</p>
<p class="muted small">Contenu de la fiche Parcoursup vérifié le {esc(CHECKED)}. La présentation de la fiche peut changer
d'une campagne à l'autre. La date d'ouverture de la carte des formations vient du calendrier officiel publié sur parcoursup.gouv.fr,
qui fait foi.</p>"""
