# OVHcloud

| | |
|---|---|
| Identifiant | `ovh` |
| Méthode | API officielle d'OVHcloud, sans navigateur |
| À saisir une fois | `application_key`, `application_secret` (votre application OVH) |
| Obtenu par le connecteur | `consumer_key`, jeton en lecture seule, gardé chiffré |
| Code par SMS | non ; une validation de lien au premier passage |
| Historique | tout le compte (83 factures, d'octobre 2020 à décembre 2026 sur le compte d'essai) |
| Données lues | numéro, date, montant TTC, PDF |
| État | validé le 2026-12-10 |

## 1. Créer son application OVH (une seule fois)

Ouvrez <https://eu.api.ovh.com/createApp/> et connectez-vous avec votre compte OVHcloud.

![Connexion avant la création d'une application OVH](img/ovh-01-createapp.png)

Donnez un nom (par exemple « OpenPaperless ») et une description, puis validez. OVH
affiche une **Application Key** et une **Application Secret** : saisissez-les dans la page
Connecteurs de Paperless, ligne OVHcloud, bouton « Credentials ».

Une application seule ne donne accès à rien : il lui faut un jeton, que le connecteur
demande lui-même.

## 2. Premier passage : valider le jeton

Au premier passage, le connecteur demande à OVH un jeton limité à la lecture :

| Méthode | Chemin |
|---|---|
| GET | `/me` |
| GET | `/me/bill` |
| GET | `/me/bill/*` |

La page Connecteurs affiche alors un lien de validation. Ouvrez-le, connectez-vous à OVH,
choisissez la durée **illimitée** et validez, puis confirmez dans la page. Le connecteur
vérifie que le jeton marche avant de le garder ; un jeton non validé n'est pas conservé.

Les passages suivants réutilisent le jeton sans rien demander.

## 3. Factures

`/me/bill` liste les numéros, `/me/bill/{id}` donne la date, le montant TTC et un lien
signé vers le PDF, téléchargé sans autre authentification. Rien ne dépend du site web :
le connecteur ne casse pas quand OVH change ses pages.

## Ce qui arrive dans Paperless

- titre : `OVHcloud 2026-12 n° FR00000001` ;
- correspondant : OVHcloud ; type : Facture ; étiquette : Abonnements ;
- date : la date de la facture ; champs : Numéro de facture, Montant.
