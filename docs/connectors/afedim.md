# Afedim Gestion (propriétaire)

| | |
|---|---|
| Identifiant | `afedim` |
| Site | espace propriétaire, `proprietaires.afedim-gestion.fr` |
| Identifiants | `AFEDIM_LOGIN` (identifiant `P...`), `AFEDIM_PASSWORD` |
| Code par SMS | non |
| Documents | **comptes rendus de gérance**, un par mois (23 sur le compte d'essai, de janvier 2025 à novembre 2026) |
| Type dans Paperless | Compte-rendu de gérance (pas « Facture ») |
| Données lues | date, solde viré au propriétaire (lu dans le PDF), PDF |
| État | inventaire validé le 2026-12-10 ; dépôt par le service à valider |

## Parcours

### 1. Connexion

Identifiant `P` suivi de chiffres et mot de passe. Une bannière de cookies couvre la page :
le connecteur clique « Refuser », comme le ferait l'utilisateur.

![Page de connexion de l'espace propriétaire](img/afedim-01-connexion.png)

### 2. Mes documents, Comptes-rendus de gérance

La carte « Comptes-rendus de gérance » s'ouvre par un lien JavaScript, d'où le clic.
Chaque compte rendu est un lien `doc.html?action=view_doc&guid=...` téléchargé avec la
session. La liste est paginée par 20 : le bouton image « Page suivante » mène aux plus
anciens. Le site ne garde que les deux dernières années.

![Liste des comptes rendus de gérance](img/afedim-03-comptes-rendus.png)

### 3. Lecture du PDF

Le compte rendu se termine par « Solde au JJ/MM/AAAA montant » : c'est ce qui est viré au
propriétaire pour la période. Le connecteur prend le dernier solde du document comme
montant. Vérifié sur les 20 premiers comptes rendus du compte d'essai : 20 sur 20.

## Ce qui arrive dans Paperless

- titre : `Afedim 2026-11 n° CRG-2026-11-19` ;
- correspondant : Afedim ; type : Compte-rendu de gérance ; étiquette : Logement ;
- date : la date du compte rendu ; champs : Numéro (la date), Montant (le solde viré).
