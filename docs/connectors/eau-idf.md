# L'Eau d'Île-de-France

| | |
|---|---|
| Identifiant | `eau-idf` |
| Site | espace particuliers, `connexion.leaudiledefrance.fr` (anciennement Veolia Eau d'Île-de-France) |
| Identifiants | `EAU_IDF_LOGIN` (adresse email), `EAU_IDF_PASSWORD` |
| Code par SMS | non |
| Historique | ce que le site garde : 2 factures annuelles (mai 2025, mai 2026) sur le compte d'essai |
| Données lues | date, numéro, montant TTC, PDF |
| État | inventaire validé le 2026-12-10 ; dépôt par le service à valider |

## Parcours

### 1. Connexion

Adresse email et mot de passe, sans code. Un identifiant refusé laisse la page de
connexion : le connecteur s'arrête en erreur, sans réessayer.

![Page de connexion de l'espace particuliers](img/eau-idf-01-connexion.png)

### 2. Factures & Paiements

Le site est un portail Salesforce. Chaque facture est une ligne avec sa date, son
numéro, son montant et son statut ; son bloc de téléchargement porte le numéro
(`div.download[data-numfacture]`).

![Historique des factures, données personnelles floutées](img/eau-idf-03-factures.png)

### 3. Téléchargement

Le PDF n'a pas d'adresse stable : un clic sur le bloc de téléchargement demande au
serveur un lien à usage unique et le navigateur reçoit le fichier. Le connecteur clique
et récupère le téléchargement.

L'échéancier de mensualisation, affiché à droite, n'est pas une facture : il n'est pas
récupéré.

## Ce qui arrive dans Paperless

- titre : `Eau d'Île-de-France 2026-05 n° 0925...` ;
- correspondant : Eau d'Île-de-France ; type : Facture ; étiquette : Énergie et eau ;
- date : la date de la facture ; champs : Numéro de facture, Montant.
