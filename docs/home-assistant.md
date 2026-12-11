# Intégration Home Assistant

L'intégration `openpaperless` (dossier `custom_components/openpaperless`, installable par
HACS) lit l'API du service OpenPaperless et en fait, sans rien d'autre à configurer :

- un **panneau « Factures »** dans la barre latérale, tenu à jour tout seul ;
- un **appareil par fournisseur** et un appareil « Factures » qui les regroupe ;
- un **calendrier des échéances** par fournisseur ;
- l'**historique mensuel** dans les statistiques de Home Assistant ;
- des **notifications** facultatives : nouvelle facture, code de sécurité demandé.

Elle ne contacte aucun site de fournisseur : c'est le service qui le fait. Elle n'a besoin ni
d'IA ni d'analyse de document : les montants, dates et échéances sont lus par les
connecteurs, dans la page ou dans le PDF, au moment du dépôt.

## Installation

1. Le service doit être joignable depuis Home Assistant : publier son port dans le
   `docker-compose.yml` (`ports: ["8080:8080"]`). Toute requête exige le jeton
   `OPENPAPERLESS_API_TOKEN`.
2. Dans HACS, le menu ⋮ en haut à droite, **Dépôts personnalisés** : ajouter
   `https://github.com/Isno-Open/OpenPaperless`, catégorie « Intégration ». Installer
   **OpenPaperless**, puis redémarrer Home Assistant.
3. Paramètres → Appareils et services → **Ajouter une intégration** → OpenPaperless :
   l'adresse du service (`http://<hôte>:8080`) et son jeton.

Le panneau « Factures » apparaît dans la barre latérale. Sa carte est livrée avec
l'intégration et chargée par elle : rien d'autre à installer.

## Le panneau « Factures »

### Vue d'ensemble

![Vue d'ensemble, montants floutés](img/ha-03-vue-ensemble.webp)

- **Ce mois-ci** : dépenses du mois, **prévision du mois** (le déjà facturé plus les
  factures attendues), à payer sous 30 jours, prochain prélèvement, total sur 12 mois, et
  le **locatif** du mois s'il y a un connecteur de gestion locative.
- **Dépenses du mois** : chaque facture, son PDF, et en italique celles qui sont attendues
  et pas encore arrivées, à leur montant habituel.
- **À payer** : les échéances à venir, avec le nombre de jours restants.
- **Dépenses par mois** : barres empilées par fournisseur sur 13 mois ; un avoir passe
  sous l'axe, la part attendue du mois en cours est en clair. Un clic ouvre le mois.
- **Dernières factures** et **Échéances** (un calendrier par fournisseur, une couleur
  chacun).

Un avoir (montant négatif) n'est jamais compté « à payer ».

### Mois par mois

![Tableau croisé, montants floutés](img/ha-04-tableau-croise.webp)

Une ligne par fournisseur, dans sa couleur, une colonne par mois. Chaque montant ouvre son
PDF ; le nom d'un fournisseur ouvre son **espace client** (adresse déclarée par son
connecteur) ; le nom d'un mois ouvre sa page.

![La page d'un mois, montants floutés](img/ha-05-page-du-mois.webp)

### Fournisseurs

![Les fournisseurs, montants floutés](img/ha-06-fournisseurs.webp)

Une carte par fournisseur, toutes de la même forme : état, dernière facture, échéance,
total sur 12 mois, dernière récupération, **prochaine vérification**, l'interrupteur
**Notifier les nouvelles factures**, le bouton **Récupérer** et le champ **Code de
sécurité**, saisissable seulement quand un site en attend un.

## Notifications

- **Où** : la liste « Notifier sur », en tête de l'onglet Fournisseurs : Home Assistant (la
  cloche), un téléphone de l'application mobile, ou tous. Un téléphone disparu retombe sur
  la cloche.
- **Nouvelle facture** : par fournisseur, avec son interrupteur ; éteint par défaut. Un
  appui sur la notification ouvre le panneau.
- **Code demandé** : actif par défaut (Paramètres → OpenPaperless → Configurer). Le code se
  saisit dans le panneau, ou dans la page Connecteurs de Paperless.
- Les événements `openpaperless_new_invoice` et `openpaperless_code_requested` partent
  toujours, pour vos propres automatisations.

## Les PDF

Un lien PDF passe par Home Assistant (`/api/openpaperless/<entrée>/document/<id>`), signé et
valable une semaine : il s'ouvre depuis le téléphone, hors du réseau local compris si Home
Assistant y est joignable. Le service ne relaie que les documents **qu'il a déposés
lui-même** ; le reste de la bibliothèque Paperless reste fermé, et son jeton ne quitte pas
le service.

## Quand le service passe chez un fournisseur

Pas de passage à heure fixe. Le rythme d'un fournisseur se lit dans ses documents :
l'écart habituel entre deux d'entre eux donne la date attendue du suivant. Le service passe
une fois par jour dans une fenêtre autour de cette date, jusqu'à ce que la facture arrive ;
une fois par semaine si elle est en retard ; au moins une fois par mois dans tous les cas.
Chaque passage est une connexion, parfois un code : il n'en demande pas pour rien.

## Pour les développeurs

- `attributes.schema.json` est la définition unique des attributs que la carte lit ; les
  essais vérifient que le capteur la respecte.
- La carte (`frontend/`, TypeScript strict et Lit) se construit en un seul fichier,
  `custom_components/openpaperless/www/openpaperless-card.js`, livré dans le dépôt :
  `cd frontend && npm ci && npm run build`. Ses types sont engendrés depuis le schéma ; la CI
  refuse un fichier livré qui ne correspond pas à ses sources.
- Essais : `pytest -c tests_ha/pytest.ini tests_ha`, dans un environnement qui a
  `pytest-homeassistant-custom-component` et `jsonschema`.
