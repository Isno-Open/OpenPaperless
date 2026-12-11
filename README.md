# OpenPaperless

Va chercher vos factures dans les espaces clients de vos fournisseurs, les range dans
[Paperless-ngx](https://docs.paperless-ngx.com/) et envoie les chiffres à Home Assistant.

La plupart des fournisseurs n'envoient plus la facture par courriel : ils préviennent
qu'elle est « disponible dans votre espace client ». OpenPaperless se connecte à votre
place, autour de la date où chaque facture est attendue, télécharge les nouvelles factures
et les dépose dans Paperless avec le fournisseur, la date, le montant et le numéro déjà
renseignés. Dans Home Assistant, un panneau « Factures » montre le mois en cours, ce qui
reste à payer, la prévision du mois et l'historique, PDF compris.

## Connecteurs

| Connecteur | Catégorie | État | Historique récupéré | Documentation |
|---|---|---|---|---|
| Free (Freebox) | Abonnements | validé | depuis juillet 2020 | [free.md](docs/connectors/free.md) |
| OVHcloud (API) | Abonnements | validé (lien à valider) | depuis octobre 2020 | [ovh.md](docs/connectors/ovh.md) |
| L'Eau d'Île-de-France | Énergie et eau | validé | factures annuelles | [eau-idf.md](docs/connectors/eau-idf.md) |
| Afedim (propriétaire) | Logement | validé | comptes rendus de gérance, 2 ans | [afedim.md](docs/connectors/afedim.md) |
| Citya (copropriétaire) | Logement | validé (code par courriel) | appels de fonds depuis 2023 | [citya.md](docs/connectors/citya.md) |
| Bouygues Telecom | Abonnements | validé (code SMS) | factures mensuelles depuis 2023 | [bouygues.md](docs/connectors/bouygues.md) |
| Engie | Énergie et eau | validé (code par courriel) | factures et avoirs depuis 2022 | [engie.md](docs/connectors/engie.md) |

**Validé** veut dire : éprouvé de bout en bout sur un vrai compte, de la connexion au
document rangé dans Paperless. Un connecteur imite un navigateur sur le site du
fournisseur : quand le site change, il peut casser. Home Assistant le signale (état
« erreur »).

## Ce qui arrive dans Paperless

Pour chaque facture, OpenPaperless crée au besoin, puis réutilise :

- le **correspondant** (Free, Veolia...) ;
- le **type de document** « Facture » ;
- une **étiquette** de catégorie : Abonnements, Énergie et eau, Logement, Impôts et État ;
- la **date de la facture** (pas celle du téléchargement) ;
- les **champs personnalisés** « Montant », « Échéance » et « Numéro de facture ».

**Tout ce classement se règle par connecteur**, dans la page Connecteurs : correspondant,
type de document, étiquettes (ou aucune), chemin de stockage, propriétaire et droits
d'accès. Un réglage laissé vide garde le comportement ci-dessus.

Il ne modifie jamais un objet qui existe déjà. Les factures déjà déposées sont retenues
dans une petite base locale, et Paperless refuse de toute façon un PDF en double.

## Home Assistant

L'**intégration** livrée dans ce dépôt (HACS) ajoute un panneau « Factures » : dépenses et
prévision du mois, ce qui reste à payer, barres par fournisseur, tableau croisé mois par
mois, une page par mois, chaque PDF à un clic, un calendrier des échéances, et des
notifications par fournisseur (nouvelle facture, code demandé), vers le téléphone de son
choix. Détail et captures : [docs/home-assistant.md](docs/home-assistant.md).

![Le panneau Factures, montants floutés](docs/img/ha-03-vue-ensemble.webp)

Sans l'intégration, un broker MQTT suffit pour un minimum : chaque fournisseur devient un
appareil par la découverte automatique (dernière facture, échéance, total sur 12 mois,
état du connecteur).

## Installation

**De A à Z**, de l'installation de Paperless-ngx jusqu'au panneau de Home Assistant :
[docs/installation.md](docs/installation.md), avec un `docker-compose.yml` complet dans
[deploy/](deploy/).

En bref, à côté d'un Paperless-ngx existant (la page Connecteurs demande en plus l'image
`ghcr.io/isno-open/paperless-ngx` et `OPENPAPERLESS_URL` côté Paperless : voir le guide),
dans son `docker-compose.yml` :

```yaml
services:
  openpaperless:
    image: ghcr.io/isno-open/openpaperless:latest
    restart: unless-stopped
    env_file: openpaperless.env
    ports:
      - "8080:8080"    # pour l'intégration Home Assistant (jeton obligatoire)
    volumes:
      - openpaperless:/data

volumes:
  openpaperless:
```

Et le fichier `openpaperless.env` :

```ini
PAPERLESS_URL=http://webserver:8000
PAPERLESS_TOKEN=...            # Paperless, Mon profil, Jeton d'API
OPENPAPERLESS_API_TOKEN=...    # obligatoire : partagé avec Paperless (page Connecteurs) ; openssl rand -hex 24
OPENPAPERLESS_CONNECTORS=free  # liste séparée par des virgules
FREE_LOGIN=fbx...
FREE_PASSWORD=...
# Facultatif : Home Assistant par MQTT seul (inutile avec l'intégration)
MQTT_HOST=192.168.1.10
MQTT_USER=...
MQTT_PASSWORD=...
```

Pas de passage à heure fixe : chaque fournisseur est visité autour de la date où sa
prochaine facture est attendue, d'après l'écart habituel entre ses documents. Dans cette
fenêtre, un passage par jour jusqu'à ce qu'elle arrive ; en dehors, aucun, sauf un passage
par mois au plus tard (avoirs, documents hors rythme). Chaque passage est une connexion,
parfois un code : le service n'en demande pas pour rien. Le bouton « Récupérer » reste là
pour passer tout de suite.

⚠️ Paperless n'accepte que les requêtes adressées à ses noms autorisés. Si
`PAPERLESS_URL` est réglé, ajoutez le nom interne du conteneur, sinon OpenPaperless reçoit
« 400 Bad Request » dès qu'il dépose un document :

```yaml
      PAPERLESS_ALLOWED_HOSTS: paperless.example.lan,webserver,localhost
```

Les identifiants saisis dans la page Connecteurs sont gardés chiffrés par le service. Ceux
de ce fichier, nommés `<CONNECTEUR>_<CLÉ>`, servent surtout aux essais en ligne de
commande ci-dessous.

### Essayer avant de déposer

```sh
docker compose run --rm openpaperless --dry-run
```

liste les factures que chaque connecteur trouve, sans rien déposer.
`--once --limit 3` dépose les trois plus anciennes, pour vérifier le rangement. En ligne de
commande, les connecteurs viennent de `OPENPAPERLESS_CONNECTORS` et leurs identifiants des
variables `<CONNECTEUR>_<CLÉ>` (pas du coffre de la page Connecteurs), et personne ne peut
saisir de code de sécurité.

## Ajouter un fournisseur

Un fournisseur de plus, c'est un connecteur : une classe Python qui se connecte, liste les
factures et télécharge leurs PDF. Le service, la page Connecteurs de Paperless et Home
Assistant le prennent en charge tout seuls. Le guide pas à pas, avec un squelette commenté,
les règles que les essais font respecter et ce qu'une PR doit contenir :
[docs/writing-a-connector.md](docs/writing-a-connector.md).

Pas développeur ? Une issue « Proposer un fournisseur » suffit pour le demander.

## Licence

AGPL-3.0. Certains parcours s'inspirent des connecteurs du projet
[Cozy](https://github.com/konnectors), sous la même licence.
