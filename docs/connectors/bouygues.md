# Bouygues Telecom

| | |
|---|---|
| Identifiant | `bouygues` |
| Site | `www.bouyguestelecom.fr/mon-compte/mes-factures` |
| Identifiants | `BOUYGUES_LOGIN` (adresse email ou numéro), `BOUYGUES_PASSWORD` |
| Code | **oui** : code par SMS à chaque nouvel appareil |
| Documents | factures de la ligne |
| État | **en cours** : connexion écrite, liste des factures à relever derrière le code |

## Parcours

### 1. Cookies et connexion

La page des factures s'ouvre sur une fenêtre de cookies ; le connecteur choisit « Continuer
sans accepter ». Le formulaire de connexion est dans un cadre intégré (`/cas/login`).

![Fenêtre de cookies sur la page de connexion](img/bouygues-01-cookies.png)

### 2. Code par SMS

Le mot de passe ne suffit pas : pour un nouvel appareil, Bouygues envoie un code, au choix
par SMS ou par courriel. Le connecteur choisit le SMS, parce que Bouygues refuse d'envoyer
deux courriels rapprochés, et demande le code dans la page Connecteurs. Il le tape dans les
six cases du site, puis garde la session pour ne pas le redemander à chaque passage.

![Les six cases du code, numéro masqué](img/bouygues-02-code.png)
