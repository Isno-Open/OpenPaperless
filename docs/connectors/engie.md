# Engie

| | |
|---|---|
| Identifiant | `engie` |
| Site | `particuliers.engie.fr/espace-client` |
| Identifiants | `ENGIE_LOGIN` (adresse email), `ENGIE_PASSWORD` |
| Code | **oui** : code de sécurité par courriel pour un nouvel appareil |
| Documents | factures d'électricité et de gaz |
| État | **en cours** : connexion écrite, liste des factures à relever derrière le code |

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
