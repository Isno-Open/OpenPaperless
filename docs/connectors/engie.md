# Engie

| | |
|---|---|
| Identifiant | `engie` |
| Site | `particuliers.engie.fr/espace-client` |
| Identifiants | `ENGIE_LOGIN` (adresse email), `ENGIE_PASSWORD` |
| Code | **oui** : code de sécurité par courriel pour un nouvel appareil |
| Documents | factures annuelles, régularisations, souscription et avoirs (9 sur le compte d'essai, de 2022 à 2026) ; les mensualités ne sont pas des factures |
| Types dans Paperless | « Facture », « Avoir » pour un document en faveur du client |
| Données lues | date, montant, et échéance de la facture annuelle, donnés par l'API du site |
| État | connexion, code par courriel et inventaire validés le 2026-12-11 ; dépôt par le service à valider |

## Parcours

### 1. Un navigateur ordinaire

Engie refuse (erreur 403 de CloudFront) un navigateur qui s'annonce « HeadlessChrome ». Le
service s'annonce comme un Chrome ordinaire, pour tous les connecteurs.

![Page de refus reçue par le navigateur sans écran](img/engie-01-bloque.png)

### 2. Connexion et code

Adresse, mot de passe et « Rester connecté », que le connecteur coche. Pour un nouvel
appareil, Engie envoie un code de sécurité par courriel : le connecteur le demande dans la
page Connecteurs, puis garde la session.

![Formulaire de connexion](img/engie-02-connexion.png)

### 3. Factures et avoirs

La page « Mes factures » lit tout dans une API JSON du site
(`situation-comptable/facture`) : la dernière facture annuelle, avec son échéance, et
l'historique rangé par année. Un client mensualisé reçoit surtout des régularisations et des
avoirs ; les mensualités, elles, ne sont pas des factures et ne sont pas déposées.

Chaque document porte l'adresse de son archive. Le site le télécharge par
`cel-ws/api/private/document/mobile/<adresse>/<nom>.pdf` : sans le nom de fichier au bout,
la réponse est un 404.
