# Installation, de A à Z

De rien jusqu'au panneau « Factures » de Home Assistant, en passant par Paperless-ngx et
sa page Connecteurs. Comptez une demi-heure. Ce parcours a été rejoué tel quel sur une
machine vierge.

Il vous faut :

- une machine qui reste allumée, avec **Docker** et **Docker Compose** : un serveur, un
  NAS, un mini-PC, un Raspberry Pi 4 ou 5 en 64 bits (images amd64 et arm64) ;
- environ 2 Go de mémoire libre (Paperless reconnaît le texte des PDF) ;
- facultatif : **Home Assistant** avec **HACS**, pour le tableau de bord.

Vous avez déjà Paperless-ngx ? Allez à [Avec un Paperless-ngx existant](#avec-un-paperless-ngx-existant).

## 1. Récupérer les deux fichiers

```sh
mkdir openpaperless && cd openpaperless
curl -fsSLO https://raw.githubusercontent.com/Isno-Open/OpenPaperless/main/deploy/docker-compose.yml
curl -fsSL -o .env https://raw.githubusercontent.com/Isno-Open/OpenPaperless/main/deploy/.env.example
```

`docker-compose.yml` décrit les quatre conteneurs : Paperless-ngx avec la page
Connecteurs, sa base PostgreSQL, son courtier Redis, et le service OpenPaperless.
`.env` porte tous les réglages : le compose ne se modifie pas.

## 2. Remplir `.env`

Les trois secrets se tirent au hasard :

```sh
for k in POSTGRES_PASSWORD PAPERLESS_SECRET_KEY OPENPAPERLESS_API_TOKEN; do
  sed -i "s|^$k=.*|$k=$(openssl rand -hex 24)|" .env
done
```

Puis, à la main dans `.env` :

| Réglage | Quoi |
|---|---|
| `PAPERLESS_URL` | l'adresse de Paperless vue de votre navigateur, par exemple `http://192.168.1.20:8000` |
| `PAPERLESS_HOST` | le même nom ou la même adresse, seul : `192.168.1.20` |
| `PAPERLESS_ADMIN_USER` | votre identifiant dans Paperless |
| `PAPERLESS_ADMIN_PASSWORD` | son mot de passe |

`PAPERLESS_TOKEN` reste vide pour l'instant : il n'existe qu'une fois Paperless lancé.

## 3. Lancer Paperless et créer le jeton du service

```sh
docker compose up -d webserver
```

Le premier démarrage prend une ou deux minutes (création de la base). Quand
`PAPERLESS_URL` répond dans le navigateur, créez le jeton avec lequel le service déposera
les factures, et rangez-le dans `.env` :

```sh
token=$(docker compose exec -T webserver python3 manage.py drf_create_token "$(grep ^PAPERLESS_ADMIN_USER= .env | cut -d= -f2)" | awk '{print $3}')
sed -i "s|^PAPERLESS_TOKEN=.*|PAPERLESS_TOKEN=$token|" .env
```

## 4. Lancer le service

```sh
docker compose up -d
```

Dans Paperless, le menu de gauche a maintenant une entrée **Connectors**, dans la
section Administration (son nom reste en anglais ; la page, elle, suit la langue de
l'interface).

![La page Connecteurs](img/connectors-05-sept-fournisseurs.webp)

## 5. Brancher un premier fournisseur

Dans **Connectors**, sur la carte d'un fournisseur :

1. **Identifiants** : ceux de votre espace client, gardés chiffrés par le service ;
2. **Classement** (facultatif) : correspondant, type de document, étiquettes, propriétaire.
   Par défaut, le nom du fournisseur et le type « Facture » ;
3. **Récupérer**. Si le site envoie un code par SMS ou par courriel, la carte le demande :
   tapez-le, le service reprend là où il attendait. Le service coche « faire confiance à
   cet appareil » partout où le site le propose, pour que le code serve longtemps.

Les factures arrivent dans Paperless, rangées, avec leur montant, leur numéro et leur
échéance. Ensuite, le service repasse seul, autour de la date où la facture suivante est
attendue.

## 6. Home Assistant

1. Le service répond sur le port 8080 de la machine, et toujours avec le jeton
   `OPENPAPERLESS_API_TOKEN` de `.env`.
2. HACS, Intégrations, menu, **Dépôts personnalisés** : ajouter
   `https://github.com/Isno-Open/OpenPaperless`, catégorie « Intégration ». Installer
   **OpenPaperless**, puis redémarrer Home Assistant.
3. Paramètres, Appareils et services, **Ajouter une intégration**, OpenPaperless :
   l'adresse `http://<machine>:8080` et le jeton `OPENPAPERLESS_API_TOKEN`.

Le panneau **Factures** apparaît dans la barre latérale. Ce qu'il montre, les
notifications et les calendriers : [home-assistant.md](home-assistant.md).

![Le panneau Factures, montants floutés](img/ha-03-vue-ensemble.webp)

## Mettre à jour

```sh
docker compose pull && docker compose up -d
```

L'image Paperless suit les versions de Paperless-ngx, avec la page Connecteurs. Côté Home
Assistant, HACS propose les mises à jour de l'intégration.

## Sauvegarder

Le volume `opdata` contient la **clé** qui chiffre vos identifiants (`secret.key`) : sans
elle, il faudra les saisir à nouveau. Sauvegardez-le avec ceux de Paperless (`data`,
`media`, `pgdata`), ou exportez Paperless avec son outil `document_exporter`.

## Avec un Paperless-ngx existant

Rien à réinstaller. Dans votre `docker-compose.yml` :

1. remplacez l'image de Paperless par `ghcr.io/isno-open/paperless-ngx:latest` : mêmes
   volumes, mêmes réglages, la page Connecteurs en plus ;
2. ajoutez à son `environment` :

   ```yaml
   OPENPAPERLESS_URL: http://openpaperless:8080
   OPENPAPERLESS_API_TOKEN: <le jeton tiré au hasard>
   ```

   et le nom `webserver` (le nom de son service dans le compose) à `PAPERLESS_ALLOWED_HOSTS` ;
3. ajoutez le service `openpaperless` tel qu'il est dans
   [deploy/docker-compose.yml](../deploy/docker-compose.yml), avec un jeton d'API de
   Paperless (Mon profil, Jeton d'API) dans `PAPERLESS_TOKEN`.

Puis `docker compose up -d`, et reprenez à l'étape 5.

## Si quelque chose coince

| Symptôme | Cause |
|---|---|
| Pas d'entrée Connectors dans Administration | l'image n'est pas `ghcr.io/isno-open/paperless-ngx` |
| « OpenPaperless est injoignable » | `OPENPAPERLESS_URL` ou `OPENPAPERLESS_API_TOKEN` différent entre Paperless et le service |
| Le service redémarre en boucle | `PAPERLESS_TOKEN` vide : étape 3 |
| « 400 Bad Request » au dépôt | `webserver` absent de `PAPERLESS_ALLOWED_HOSTS` |
| Home Assistant : « Jeton refusé » | ce n'est pas `OPENPAPERLESS_API_TOKEN` de `.env` |

`docker compose logs openpaperless` dit ce que fait le service, fournisseur par
fournisseur.
