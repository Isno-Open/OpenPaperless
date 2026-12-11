# OpenPaperless

Va chercher vos factures dans les espaces clients de vos fournisseurs, les range dans
[Paperless-ngx](https://docs.paperless-ngx.com/) et envoie les chiffres à Home Assistant.

La plupart des fournisseurs n'envoient plus la facture par courriel : ils préviennent
qu'elle est « disponible dans votre espace client ». OpenPaperless se connecte à votre
place, une fois par jour, télécharge les nouvelles factures et les dépose dans Paperless
avec le fournisseur, la date, le montant et le numéro déjà renseignés.

## Connecteurs

| Connecteur | Catégorie | État | Historique récupéré | Documentation |
|---|---|---|---|---|
| Free (Freebox) | Abonnements | validé | depuis juillet 2020 | [free.md](docs/connectors/free.md) |
| OVHcloud (API) | Abonnements | validé | depuis octobre 2020 | [ovh.md](docs/connectors/ovh.md) |
| L'Eau d'Île-de-France | Énergie et eau | inventaire validé | 2 factures annuelles | [eau-idf.md](docs/connectors/eau-idf.md) |
| Afedim (propriétaire) | Logement | inventaire validé | comptes rendus de gérance, 2 ans | [afedim.md](docs/connectors/afedim.md) |
| Citya (copropriétaire) | Logement | inventaire validé | appels de fonds depuis 2023 | [citya.md](docs/connectors/citya.md) |
| Bouygues Telecom | Abonnements | inventaire validé (code SMS) | factures mensuelles depuis 2023 | [bouygues.md](docs/connectors/bouygues.md) |
| Engie | Énergie et eau | inventaire validé (code par courriel) | factures et avoirs depuis 2022 | [engie.md](docs/connectors/engie.md) |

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

Si un broker MQTT est configuré, chaque fournisseur devient un appareil dans Home
Assistant, par la découverte automatique, sans rien installer :

| Capteur | Exemple |
|---|---|
| Dernière facture | 49,99 € |
| Date de la dernière facture | 2026-12-01 |
| Échéance | 2026-12-15 |
| Total sur 12 mois | 599,88 € |
| État du connecteur | ok, erreur, code demandé |

## Installation

À côté de Paperless-ngx, dans son `docker-compose.yml` :

```yaml
  openpaperless:
    image: ghcr.io/isno-open/openpaperless:latest
    restart: unless-stopped
    env_file: openpaperless.env
    volumes:
      - openpaperless:/data
```

Et le fichier `openpaperless.env` :

```ini
PAPERLESS_URL=http://webserver:8000
PAPERLESS_TOKEN=...            # Paperless, Mon profil, Jeton d'API
OPENPAPERLESS_API_TOKEN=...    # obligatoire : partagé avec Paperless (page Connecteurs) ; openssl rand -hex 24
OPENPAPERLESS_CONNECTORS=free  # liste séparée par des virgules
FREE_LOGIN=fbx...
FREE_PASSWORD=...
# Facultatif : Home Assistant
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

Les identifiants d'un connecteur se nomment `<CONNECTEUR>_<CLÉ>`. Ils restent dans ce
fichier, sur votre machine.

### Essayer avant de déposer

```sh
docker compose run --rm openpaperless --dry-run
```

liste les factures que chaque connecteur trouve, sans rien déposer.
`--once --limit 3` dépose les trois plus anciennes, pour vérifier le rangement.

## Écrire un connecteur

Un connecteur est une classe qui déclare son identité (`id`, `name`, `category`) et
implémente `login` et `list_invoices`. Voir [`connectors/free.py`](src/openpaperless/connectors/free.py).
Chaque connecteur a sa page dans `docs/connectors/`, avec les captures du parcours ; un
test refuse un connecteur sans documentation.

Quand le site demande un code, le connecteur le demande dans la page Connecteurs
(`await self.code(...)`), jamais ailleurs. Et quand le formulaire propose « faire confiance
à cet appareil » ou « se souvenir de moi », il le coche (`await self.trust_device(...)`) :
un code saisi une fois doit servir le plus longtemps possible. Un test vérifie que chaque
connexion par formulaire l'appelle.

## Licence

AGPL-3.0. Certains parcours s'inspirent des connecteurs du projet
[Cozy](https://github.com/konnectors), sous la même licence.
