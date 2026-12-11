# Bouygues Telecom

| | |
|---|---|
| Identifiant | `bouygues` |
| Site | `www.bouyguestelecom.fr/mon-compte/mes-factures` |
| Identifiants | `BOUYGUES_LOGIN` (adresse email ou numéro), `BOUYGUES_PASSWORD` |
| Code | **oui** : code par SMS à chaque nouvel appareil |
| Documents | factures mensuelles (36 sur le compte d'essai, de décembre 2023 à novembre 2026) |
| Données lues | date, échéance et montant, donnés par l'API du site |
| État | connexion, code SMS et inventaire validés le 2026-12-11 ; dépôt par le service à valider |

## Parcours

### 1. Cookies et connexion

La page des factures s'ouvre sur une fenêtre de cookies ; le connecteur choisit « Continuer
sans accepter ». Le formulaire de connexion est dans un cadre intégré (`/cas/login`).

![Fenêtre de cookies sur la page de connexion](img/bouygues-01-cookies.png)

### 2. Code par SMS

Le mot de passe ne suffit pas : pour un nouvel appareil, Bouygues envoie un code, au choix
par SMS ou par courriel. Le connecteur coche « faire confiance », choisit le SMS, parce que Bouygues refuse d'envoyer
deux courriels rapprochés, et demande le code dans la page Connecteurs. Il le tape dans les
six cases du site, puis garde la session pour ne pas le redemander à chaque passage.

![Les six cases du code, numéro masqué](img/bouygues-02-code.png)

Une fois le code accepté, le site affiche « C'est parfait, votre équipement est bien
enregistré » et un bouton « Continuer », que le connecteur clique.

### 3. Liste des factures

La page « Mes factures » demande sa liste à l'API GraphQL du site (`GetInvoices`), limitée
aux dix dernières. Le connecteur rejoue cette requête, avec les mêmes en-têtes, en demandant
tout l'historique. L'API REST `/comptes-facturation/<id>/factures` n'en rend que douze, d'où
ce choix.

Chaque facture porte un lien `facturePDF` ; sa réponse donne l'action `telecharger`, qui
rend le PDF. Les dates de l'API sont en UTC : « 2026-11-26T23:00:00Z » est le 27 novembre
à Paris, date imprimée sur la facture.
