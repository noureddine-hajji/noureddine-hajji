"""Sprint Q1 (owner, 2026-11-13): the trust and compliance pages, ONE source for the server page and the app.

Pages: À propos, Contact, Mentions légales, Politique de confidentialité, Déclaration d'accessibilité. Each is served as an
indexable page at its own address (`/a-propos`…, rendered by the server, readable without JavaScript) and to the app
through `/api/page/<slug>` (same HTML). Owner's choices: the publisher is "M. N. HAJJI, à titre personnel" and also the
publication director; the contact is an on-site form (no address published, see contact.py); the tagline is TAGLINE.

Rules (scripts/redteam_conformite.py):
  - the legal notice names the publisher, the publication director, the host (name and postal address) and the licences
    of the data the site serves (generated from sources.py: every source "en_ligne" is listed, none is forgotten);
  - the privacy page names every third party the pages contact (host, analytics store, map tiles) and every kind of data
    kept, with its retention, read from the code's own constants (never retyped);
  - the accessibility statement does not claim conformity without an audit ("non conforme" in the RGAA sense), lists the
    known limits, the checks actually run, a contact and the Défenseur des droits;
  - vouvoiement everywhere, every stored string escaped.
"""
from __future__ import annotations

import html

from . import aide as AI
from . import chiffres as CH
from . import methode_robustesse as MR
from . import analytics as A
from . import config
from . import contact as C
from . import sources as S

SITE = "SupCompass"
TAGLINE = "Les chiffres officiels de l'orientation post-bac, expliqués"
PUBLISHER = "M. N. HAJJI"
# one date a page (28 December 2026): the privacy page still said 20 December after four changes of its text. Changing the text of one of these
# functions without its date fails QC12 of redteam_conformite.py
UPDATED = {"a-propos": "31 décembre 2026", "mentions-legales": "1er janvier 2027", "confidentialite": "30 décembre 2026", "accessibilite": "31 décembre 2026"}
HOST = {"name": "Vercel Inc.", "address": "440 N Barranca Ave #4133, Covina, CA 91723, États-Unis", "url": "https://vercel.com"}
STORE = {"name": "Upstash, Inc.", "country": "États-Unis", "url": "https://upstash.com"}
TILES = {"name": "OpenStreetMap Foundation", "country": "Royaume-Uni", "host": "tile.openstreetmap.org",
         "policy": "https://osmfoundation.org/wiki/Privacy_Policy"}
DEFENSEUR = "https://formulaire.defenseurdesdroits.fr/"
CNIL = "https://www.cnil.fr/fr/plaintes"
SLUGS = ("a-propos", "contact", "mentions-legales", "confidentialite", "accessibilite", "aide", "nos-chiffres", "robustesse", "robustesse-technique")   # "aide": Q4 (aide.py); "nos-chiffres": chiffres.py; "robustesse": methode_robustesse.py
FOOTER = (("aide", "Se faire aider"), ("nos-chiffres", "Nos chiffres et Parcoursup"), ("robustesse", "Méthode de la robustesse 2035"), ("a-propos", "À propos"), ("contact", "Contact"), ("mentions-legales", "Mentions légales"),
          ("confidentialite", "Confidentialité"), ("accessibilite", "Accessibilité : non conforme"))


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def _years() -> str:
    return f"{min(config.YEARS)}–{max(config.YEARS)}"


def _link(url: str, text: str | None = None) -> str:
    return f'<a href="{esc(url)}" rel="noopener">{esc(text or url)}</a>'


def _sources() -> str:
    rows = [s for s in S.SOURCES if s.get("status") == "en_ligne"]
    items = "".join(f"<li>{esc(s['title'])} — {esc(s['producer'])} ({esc(s.get('licence') or 'licence non précisée')})"
                    f"{' : ' + _link(s['url'], 'source') if s.get('url') else ''}</li>" for s in rows)
    return f"<ul class=\"legal-list\">{items}</ul>"


def _contact_link() -> str:
    return '<a href="/contact">formulaire de contact</a>'


def a_propos() -> str:
    return f"""<h1>À propos de {SITE}</h1>
<p>{SITE} rend lisibles les chiffres publics de l'orientation après le bac : taux d'accès, profil des admis, rapports des jurys,
réussite, poursuite d'études et métiers. Les données viennent des campagnes Parcoursup {_years()} publiées par le ministère
(SIES) et d'autres sources officielles, citées sur chaque page.</p>
<h2>Qui fait {SITE} ?</h2>
<p>{SITE} est un projet personnel et indépendant, édité par {PUBLISHER} à titre personnel. Il n'est affilié ni à Parcoursup,
ni au ministère de l'Enseignement supérieur, ni à un établissement. Le site est gratuit, sans publicité, sans compte et sans
revente de données.</p>
<p><strong>Qui paie ?</strong> {SITE} est payé par son éditeur, sur ses fonds personnels. Aucun établissement, aucune école et
aucune marque ne paie pour y figurer ou y être mieux placé.</p>
<p><strong>Et si le site s'arrêtait ?</strong> Nous l'annoncerions à l'avance sur la page d'accueil. Vos vœux sont enregistrés
sur Parcoursup, jamais chez nous. Votre liste {SITE} reste dans votre navigateur. Imprimez-la avant l'arrêt du site :
elle ne s'affichera plus ensuite.</p>
<h2>Ce que {SITE} fait, et ne fait pas</h2>
<ul class="legal-list">
<li>Il reprend les indicateurs officiels tels qu'ils sont publiés, sans les recalculer. Un chiffre calculé par {SITE} est
toujours signalé comme une « estimation ».</li>
<li>Il montre des résultats des campagnes passées, <strong>jamais des chances d'admission</strong>.</li>
<li>Il ne remplace ni la fiche officielle de chaque formation sur Parcoursup, qui fait foi, ni l'avis de votre professeur
principal, d'un psychologue de l'Éducation nationale ou d'un centre d'information et d'orientation (CIO).</li>
</ul>
<h2>Méthode et sources</h2>
<p>La méthode de chaque chiffre est expliquée à côté de lui (bouton « i »), dans le <a href="/#/glossaire">glossaire</a> et
sur la page <a href="/#/qualite">Qualité des données</a>. Les sources et leur date de lecture sont sur
<a href="/#/qualite/sources">Qualité des données</a>. Leurs licences figurent aussi dans les
<a href="/mentions-legales">mentions légales</a>.</p>
<h2>Une erreur, une question ?</h2>
<p>Écrivez-nous avec le {_contact_link()}. Chaque signalement d'erreur est vérifié sur les données officielles.</p>
<p class="muted small">Page mise à jour le {UPDATED['a-propos']}.</p>"""


def contact() -> str:
    return f"""<h1>Écrire à {SITE} ou signaler une erreur</h1>
<p>Une erreur dans un chiffre ou un texte, une question, une suggestion : ce formulaire arrive directement à l'éditeur du site.
Aucune adresse e-mail n'est demandée ; vous pouvez en laisser une si vous souhaitez une réponse.</p>
<div id="contact-form"><noscript><p class="warn">Le formulaire a besoin de JavaScript. Activez-le pour envoyer un message.</p></noscript></div>
<h2>Ce qui est conservé</h2>
<p>Votre message, son sujet, la page concernée et, si vous l'indiquez, votre adresse pour vous répondre. Ni votre adresse IP,
ni votre navigateur ne sont enregistrés avec le message. Les messages sont supprimés automatiquement au bout de
{C.retention_months()} mois. Détails dans la <a href="/confidentialite">politique de confidentialité</a>.</p>
<p class="muted small">Pour une question sur votre dossier Parcoursup, adressez-vous à la plateforme Parcoursup : {SITE}
n'a aucun accès aux dossiers des candidats.</p>"""


def mentions_legales() -> str:
    return f"""<h1>Mentions légales</h1>
<h2>Éditeur du site</h2>
<p>{SITE} est édité par {PUBLISHER}, à titre personnel et non professionnel. Contact : {_contact_link()}.</p>
<p>Conformément à l'article 1-1 de la loi n° 2004-575 du 21 juin 2004 pour la confiance dans l'économie numérique, l'éditeur,
qui agit à titre non professionnel, a communiqué ses éléments d'identification à l'hébergeur.</p>
<h2>Directeur de la publication</h2>
<p>{PUBLISHER}.</p>
<h2>Hébergeur</h2>
<p>{esc(HOST['name'])}, {esc(HOST['address'])} — {_link(HOST['url'])}.</p>
<h2>Indépendance</h2>
<p>{SITE} est un site indépendant. Il n'est affilié ni à Parcoursup, service du ministère chargé de l'enseignement
supérieur, ni à ce ministère, ni à aucun établissement. Les noms de formations et d'établissements sont ceux des données
publiques.</p>
<h2>Données et licences</h2>
<p>Les chiffres affichés viennent des jeux de données publics suivants, réutilisés selon leur licence. Les indicateurs
officiels sont repris tels qu'ils sont publiés ; un chiffre calculé par {SITE} est signalé comme une estimation.</p>
{_sources()}
<p>La date de lecture de chaque source est sur la page <a href="/#/qualite/sources">Qualité des données</a>.</p>
<p>Fond de carte : © les contributeurs d'OpenStreetMap (licence ODbL), affiché avec la bibliothèque Leaflet (licence BSD).
Polices de caractères hébergées par le site, sous licence SIL Open Font License. Les QR codes sont dessinés dans le
navigateur avec la bibliothèque qrcode-generator de Kazuhiko Arase (licence MIT) ; « QR Code » est une marque de DENSO WAVE.</p>
<h2>Responsabilité</h2>
<p>Les chiffres décrivent les campagnes passées ; ce ne sont pas des chances d'admission. La fiche de chaque formation sur
Parcoursup fait foi. Malgré le soin apporté aux vérifications, une erreur reste possible : signalez-la avec le
{_contact_link()}, elle sera corrigée.</p>
<h2>Propriété intellectuelle</h2>
<p>Les textes, la mise en page et les illustrations propres à {SITE} appartiennent à son éditeur, sauf mention contraire.
Les données publiques restent soumises à leur licence d'origine, citée ci-dessus.</p>
<h2>Vos données personnelles</h2>
<p>Voir la <a href="/confidentialite">politique de confidentialité</a>.</p>
<p class="muted small">Page mise à jour le {UPDATED['mentions-legales']}.</p>"""


def confidentialite() -> str:
    months = C.retention_months()
    return f"""<h1>Politique de confidentialité</h1>
<p>{SITE} fonctionne sans compte, sans cookie et sans publicité. Cette page dit précisément ce qui est envoyé, ce qui est
conservé, pendant combien de temps, et à qui.</p>
<p><strong>En trois lignes</strong></p>
<ul class="legal-list">
<li>Votre profil, votre moyenne et votre liste sont gardés dans votre navigateur, pas chez nous.</li>
<li>Pour afficher vos résultats, le site reçoit votre bac, vos spécialités, votre mention, votre académie si vous l'avez
indiquée et les numéros des formations, sans votre nom. Le site reçoit aussi les mots que vous cherchez. Ils sont comptés et
gardés {A.QUERY_RETENTION_DAYS} jours au plus, sans votre nom.</li>
<li>Pas de compte, pas de publicité, pas de cookie. Les visites sont comptées avec un pseudonyme qui change chaque jour.</li>
</ul>
<h2>Responsable du traitement</h2>
<p>{PUBLISHER}, éditeur du site. Contact : {_contact_link()}.</p>
<h2>1. Votre profil et votre liste de vœux restent dans votre navigateur</h2>
<p>Votre situation, votre bac, vos spécialités, votre mention, votre moyenne, votre académie, votre lycée et votre liste de vœux
sont enregistrés <strong>uniquement dans votre navigateur</strong> (stockage local). {SITE} ne les conserve pas.</p>
<p>Les brouillons de projet de formation motivé que vous écrivez sur {SITE}, et les points que vous y cochez, restent eux aussi
dans votre navigateur : ils ne sont jamais envoyés au site. Vous pouvez les effacer formation par formation, ou en vidant les
données du site dans votre navigateur.</p>
<p>Les pistes que vous gardez dans « Je ne sais pas quoi faire » restent, elles aussi, dans votre navigateur : elles ne sont
jamais envoyées au site. Vous pouvez les y retirer une par une.</p>
<p>Pour lire les formations selon votre profil, la page envoie au serveur, sans aucun identifiant, ce dont le calcul a
besoin :</p>
<ul class="legal-list">
<li>la série, les spécialités et la tranche de mention, pour situer chaque formation ;</li>
<li>votre série et vos spécialités de bac technologique, ou votre spécialité de bac professionnel, pour lire votre zone sur le taux de votre série ou de votre spécialité quand le rapport du jury le publie, et pour lire votre liste de vœux ;</li>
<li>votre académie, si vous l'avez indiquée, avec le plan B, « Où je me situe », votre liste de vœux et la recherche de
formations, pour présenter d'abord les formations de votre académie (pour « Je me réoriente », elle reste dans votre navigateur) ;</li>
<li>les codes des formations de votre liste de vœux, pour la lire, et ceux de votre liste à part de vœux en apprentissage ;</li>
<li>les codes des formations que vous comparez (comparateur) et ceux de votre liste quand vous préparez vos projets de formation motivés.</li>
</ul>
<p><strong>Votre liste de vœux</strong> (les codes de ses formations, avec votre profil), les formations du comparateur,
celles de la page « Préparer mes projets » et celles que la carte affiche sont envoyées dans le corps de la demande, jamais dans son adresse : elles ne
figurent donc pas dans les journaux techniques de l'hébergeur. Pour situer les
formations (« Où je me situe », la carte, le plan B), la page met dans l'adresse votre série, vos spécialités, votre tranche
de mention et votre académie si vous l'avez indiquée ; pour un bac technologique ou professionnel, aussi votre série ou votre spécialité. Ces adresses ne contiennent aucune formation de votre liste. Les
réponses sont les mêmes pour tous les élèves du même profil : l'hébergeur peut les garder en mémoire, et le site reste rapide. Il
peut aussi garder ces adresses, avec l'adresse IP, brièvement dans ses journaux techniques.</p>
<p>La recherche de formations envoie les mots que vous tapez et, si vous l'avez indiquée dans votre profil, votre académie.
Ces mots sont dans le corps de la demande, jamais dans son adresse :
entre deux formations aussi proches de vos mots, celle de votre académie passe en premier ; elle ne retire aucune formation. Le lieu choisi (ville, département, région ou
académie), votre moyenne et les filtres restent dans votre navigateur. Un lien de recherche partagé porte, après le
« # », vos mots, le lieu tapé et vos filtres : votre navigateur ne l'envoie pas au site, et il ne contient ni votre profil,
ni « Ma ville », ni vos zones. Votre lycée n'est jamais envoyé. Le lien « Transférer sur mon autre appareil » porte, après le « # », les numéros des
formations de votre liste, vos pistes gardées et votre profil, moyenne comprise, jamais votre académie, votre lycée ni votre ville : il n'est pas
envoyé au site et sert à vous seul. Le lien de partage de votre liste porte, après le « # », les numéros des formations,
votre profil si vous cochez la case et votre moyenne seulement si vous cochez aussi « Joindre aussi ma moyenne » : il n'est pas
envoyé au site, mais la personne à qui vous le donnez la lit ; la page qui l'ouvre garde la moyenne dans le navigateur. {SITE} ne relie aucune de ces demandes à votre identité. Il compte les recherches tapées, comme l'explique la partie 2. Vous pouvez tout effacer depuis « Mon profil » ou en vidant les données du site dans votre navigateur.</p>
<p><strong>Sur un ordinateur partagé</strong> (CDI, salle informatique, bibliothèque), cochez dans « Mon profil » la case
« Ordinateur partagé » : votre profil et votre liste ne sont alors gardés que dans l'onglet ouvert et s'effacent quand vous
le fermez. L'historique du navigateur, lui, garde les pages ouvertes, avec le nom des formations. Il garde aussi l'adresse
d'une liste partagée, qui peut contenir un profil. Pour ne rien laisser, ouvrez {SITE} dans une fenêtre de navigation privée.</p>
<h2>2. Mesure d'audience, sans cookie</h2>
<p>{SITE} compte ses visites pour s'améliorer, sans cookie et sans chercher à savoir qui vous êtes. Au bout de {A.SEEN_TTL // 86400} jours au plus,
il ne reste que des totaux par jour, sans lien avec vous.</p>
<p>Pour cela, la page lit dans votre navigateur quelques informations
techniques, et rien d'autre : la largeur de l'écran, le site d'où vous arrivez et les mesures de vitesse du chargement. Elle
lit aussi le signal « Ne pas me pister », pour le respecter. La largeur de l'écran sert seulement à savoir si vous êtes sur un
téléphone, une tablette ou un ordinateur. Rien n'est gardé sur votre appareil pour cette mesure. Seule votre réponse à
« Cette page vous a aidé ? » est notée dans l'onglet ouvert, pour ne pas vous reposer la question ; elle s'efface quand vous
le fermez.</p>
<p>Aucune adresse IP et aucun
identifiant de navigateur n'est enregistré : un visiteur est un pseudonyme. Il est calculé à chaque demande à partir de
votre adresse IP, du nom de votre navigateur et de la date du jour, avec une clé secrète du site. L'adresse IP et le navigateur servent à ce
calcul puis sont oubliés. Le pseudonyme change chaque jour : il ne permet pas de relier deux jours de visite. Pendant
{A.SEEN_TTL // 86400} jours au plus, il reste à côté de ce pour quoi il a été compté (les fiches vues, les recherches tapées, les
actions et la réponse sur la liste décrites plus bas), uniquement pour compter chaque visiteur une seule fois par jour ; il est
ensuite effacé. Seuls des compteurs par jour sont alors conservés, {A.RETENTION_DAYS} jours au plus. Les recherches tapées sont
normalisées (e-mails, adresses web et nombres masqués), gardées {A.QUERY_RETENTION_DAYS} jours au plus (une recherche tapée une
seule fois disparaît donc au bout de {A.QUERY_RETENTION_DAYS} jours), et n'apparaissent dans les statistiques que si au moins
{A.K_ANON} visiteurs différents les ont tapées le même jour.</p>
<p>À la première page d'une visite, le site note aussi d'où vous arrivez (un moteur de recherche, un réseau social…), ramené à
une courte liste fixée à l'avance : tout autre site est compté « autre ». L'adresse exacte de la page d'origine n'est pas gardée.</p>
<p>Le site compte aussi quelques actions, sans jamais la formation concernée : un vœu ajouté à la liste, un plan B ouvert,
un onglet de fiche ouvert, un clic vers le site Parcoursup, l'ouverture d'une étape de « Où je me situe », un vote « Cette page
vous a aidé ? » et le nombre d'erreurs du site dans votre navigateur. Quand vous lisez votre liste dans « Mes vœux », il compte une seule réponse, oui ou non : votre
liste a-t-elle au moins un vœu de sécurité solide ? Ni la liste ni ses formations ne sont envoyées pour cela. Une réponse est
comptée par visiteur et par jour, et le résultat n'est affiché que s'il y a au moins {A.K_ANON} réponses.</p>
<p>Il mesure aussi la vitesse du site telle que vous la vivez. Votre navigateur mesure lui-même chaque chargement de page :
l'affichage, la réponse quand vous touchez un bouton, la stabilité de l'écran et la réponse du serveur. Ces mesures sont envoyées
une seule fois par chargement, en tranches (par exemple « 1 à 2,5 secondes »). Elles partent avec la page d'arrivée et le type
d'appareil (téléphone, tablette ou ordinateur). Jamais un temps exact, ni la formation vue. Elles servent à repérer un site
devenu lent.</p>
<p>Cette mesure sert uniquement aux statistiques de {SITE} (intérêt légitime de l'éditeur : savoir quelles pages servent,
pour améliorer le site), n'est croisée avec aucun autre traitement et ne suit personne d'un site à l'autre. Si votre navigateur envoie le signal « Ne pas me pister » (Do Not Track) ou Global Privacy Control,
aucune mesure n'est faite.</p>
<h2>3. Formulaire de contact</h2>
<p>Si vous écrivez avec le {_contact_link()}, sont conservés : le sujet choisi, votre message, la page et la formation
concernées, le jour d'envoi et, seulement si vous la donnez, votre adresse e-mail pour vous répondre. Ni votre adresse IP,
ni votre navigateur ne sont enregistrés avec le message. Ces informations servent uniquement à vous répondre et à corriger
le site (intérêt légitime de l'éditeur). Elles sont supprimées automatiquement au bout de {months} mois. Pour limiter les
abus, le nombre de messages envoyés dans la journée est compté sous un pseudonyme calculé à partir de votre adresse IP. Ce
compteur est effacé au bout de deux jours. L'adresse IP n'est pas enregistrée.</p>
<p>Si vous avez moins de 15 ans, demandez l'accord d'un parent avant de laisser votre adresse e-mail.</p>
<h2>4. Carte des formations</h2>
<p>Quand la carte s'affiche à l'écran, votre navigateur télécharge le fond de carte auprès des serveurs de
{esc(TILES['name'])} ({esc(TILES['country'])}), qui voient alors votre adresse IP, selon
{_link(TILES['policy'], 'leur politique de confidentialité')}. La liste des formations fonctionne sans la carte. La
recherche par lieu (ville, département, région) se fait dans votre navigateur : ce lieu n'est jamais envoyé à {SITE}. Les images de la carte demandées à
{esc(TILES['name'])} sont celles de la zone affichée : ces serveurs voient donc la région que vous regardez.</p>
<h2>5. Coordonnées publiées par les formations</h2>
<p>Les fiches des formations sur Parcoursup, les rapports des jurys, les critères de classement et les pages des journées
portes ouvertes publient des adresses e-mail et des numéros de téléphone. Ce sont ceux d'un service, et parfois ceux d'une personne, par exemple un
référent handicap. {SITE} les reprend tels qu'ils sont publiés, pour que vous puissiez écrire ou appeler en un clic. Il n'en
ajoute aucun et ne s'en sert pour rien d'autre (intérêt légitime de l'éditeur : aider les élèves à joindre les formations).
Ces coordonnées figurent aussi dans les fichiers de données du site, publiés en accès libre.</p>
<p>Une adresse ou un numéro vous concerne et vous souhaitez le voir retiré ? Écrivez avec le {_contact_link()}, en indiquant
la formation et la coordonnée. Elle est alors masquée sur tout le site et dans les fichiers de données suivants. Elle reste
sur Parcoursup tant que la formation la publie.</p>
<h2>6. Hébergement et prestataires</h2>
<ul class="legal-list">
<li><strong>{esc(HOST['name'])}</strong> ({_link(HOST['url'], 'vercel.com')}), hébergeur : comme tout hébergeur, il
reçoit l'adresse IP et la page demandée à chaque visite et peut les garder brièvement dans ses journaux techniques.</li>
<li><strong>{esc(STORE['name'])}</strong> ({esc(STORE['country'])}), base de données qui conserve les compteurs d'audience,
les messages du formulaire et, pendant deux jours, le compteur qui limite les abus.</li>
</ul>
<p>Ces prestataires peuvent traiter des données hors de l'Union européenne ; ces transferts sont encadrés par les garanties
prévues dans leurs conditions (clauses contractuelles types de la Commission européenne ou cadre de protection des données
UE–États-Unis). {SITE} n'utilise aucun autre service tiers : pas de réseau social, pas de régie publicitaire, pas d'outil de
mesure externe, polices de caractères hébergées par le site, aucune page qui charge un script ou une police d'un autre site.</p>
<h2>7. Vos droits</h2>
<p>Vous pouvez demander l'accès à vos données, leur rectification ou leur effacement, et vous opposer à leur traitement, avec
le {_contact_link()}. Vous pouvez aussi demander que leur utilisation soit suspendue le temps d'examiner votre demande (droit à
la limitation). Pour retrouver votre message, indiquez le jour d'envoi, quelques mots de son texte et, si vous
l'aviez laissée, votre adresse e-mail. Si vous estimez que vos droits ne sont pas respectés, vous pouvez saisir la CNIL :
{_link(CNIL, 'cnil.fr')}.</p>
<p class="muted small">Page mise à jour le {UPDATED['confidentialite']}.</p>"""


def accessibilite() -> str:
    return f"""<h1>Déclaration d'accessibilité</h1>
<p>{PUBLISHER} s'engage à rendre {SITE} accessible à toutes et à tous, y compris avec un lecteur d'écran, au clavier seul,
avec un zoom important ou sur un petit écran. Cette déclaration s'applique à l'ensemble du site.</p>
<h2>État de conformité</h2>
<p>{SITE} <strong>n'a pas encore fait l'objet d'un audit de conformité</strong> au référentiel général d'amélioration de
l'accessibilité (RGAA 4.1). En l'absence d'audit, il est déclaré <strong>non conforme</strong> au sens du RGAA, même si
le site vise le niveau AA des règles internationales WCAG 2.2.</p>
<h2>Ce qui est vérifié à chaque modification</h2>
<ul class="legal-list">
<li>Un contrôle automatique (outil axe-core) des règles WCAG 2.2 A et AA sur les pages principales, en thème clair et
sombre, sur grand écran et sur téléphone.</li>
<li>Des contrôles programmés : un seul titre principal par page, titres dans l'ordre, nom de page annoncé et focus placé
sur le titre après chaque navigation, lien d'évitement, contrastes d'au moins 4,5:1 pour le texte, champs de formulaire
étiquetés, affichage sans défilement horizontal à 320 pixels de large, animations réduites si vous le demandez.</li>
<li>Des tableaux qui annoncent leurs titres de colonnes et de lignes à un lecteur d'écran.</li>
</ul>
<h2>Limites connues</h2>
<ul class="legal-list">
<li>La carte des formations (fond OpenStreetMap) est difficile à utiliser sans la vue : la liste des formations, à côté,
donne les mêmes informations et se parcourt au clavier.</li>
<li>Les graphiques ont un nom accessible et, le plus souvent, un tableau des mêmes chiffres ; certains détails ne sont
lisibles qu'au survol.</li>
<li>Les rapports des jurys sont des documents PDF publiés par les formations sur Parcoursup : leur accessibilité ne
dépend pas de {SITE}.</li>
<li>Le site n'a pas encore été testé de bout en bout avec un lecteur d'écran (NVDA, VoiceOver) : c'est prévu.</li>
</ul>
<h2>Technologies utilisées</h2>
<p>HTML5, CSS, JavaScript, SVG.</p>
<h2>Retour d'information et contact</h2>
<p>Si vous n'arrivez pas à accéder à un contenu ou à un service, écrivez avec le {_contact_link()} : une alternative
accessible vous sera proposée et le défaut sera corrigé.</p>
<h2>Voies de recours</h2>
<p>Si vous signalez un défaut d'accessibilité sans obtenir de réponse satisfaisante, vous pouvez saisir le Défenseur des
droits : {_link(DEFENSEUR, 'formulaire en ligne')}, un délégué près de chez vous, ou un courrier gratuit, sans timbre, à
Défenseur des droits, Libre réponse 71120, 75342 Paris CEDEX 07.</p>
<p class="muted small">Déclaration établie le {UPDATED['accessibilite']}.</p>"""


PAGES = {
    "a-propos": ("À propos", "Qui édite SupCompass, ce que le site fait et ne fait pas, sa méthode et ses sources.", a_propos),
    "contact": ("Contact et signalement d'erreur", "Écrire à SupCompass ou signaler une erreur dans un chiffre ou un texte.", contact),
    "mentions-legales": ("Mentions légales", "Éditeur, hébergeur, sources de données et licences de SupCompass.", mentions_legales),
    "confidentialite": ("Politique de confidentialité", "Ce que SupCompass envoie, conserve et pendant combien de temps : "
                        "sans compte, sans cookie, sans publicité.", confidentialite),
    "accessibilite": ("Déclaration d'accessibilité", "État de conformité de SupCompass au RGAA, limites connues et recours.",
                      accessibilite),
    "aide": ("Se faire aider pour choisir", "Les services gratuits qui aident à choisir ses études : professeur principal, "
             "psychologue de l'Éducation nationale, CIO, Mon orientation en ligne, numéro vert Parcoursup.", AI.page),
    "nos-chiffres": ("Nos chiffres et ceux de Parcoursup", "Pourquoi SupCompass ne donne pas de probabilité d'admission, et ce "
                     "que ses chiffres ajoutent à ceux de la fiche Parcoursup.", CH.page),
    "robustesse": ("Comment on calcule la robustesse 2035", "La méthode de l'estimation de robustesse 2035 des métiers et des "
                   "formations, ses sources, ses garde-fous et les versions du modèle.", MR.page),
    # owner, 2026-12-15: /robustesse is written for parents and lycéens; the full method, its tests and versions live here
    "robustesse-technique": ("Robustesse 2035 : la méthode détaillée", "Pour les spécialistes : les sources, les formules, les "
                             "tests de la robustesse 2035 et les versions du modèle.", MR.technique),
}


def page(slug: str) -> dict | None:
    p = PAGES.get(slug)
    if p is None:
        return None
    title, description, body = p
    return {"slug": slug, "title": title, "description": description, "html": body()}


def body(slug: str) -> str:
    """The server-rendered page: the same HTML the app shows, kept if the app cannot load (data-seo)."""
    p = page(slug)
    return f'<article class="card legal" data-seo="{esc(slug)}">{p["html"]}</article>'


def footer() -> str:
    return "".join(f'<a href="/{s}">{esc(t)}</a>' for s, t in FOOTER)          # spaced by the flex gap (no orphan "·")
