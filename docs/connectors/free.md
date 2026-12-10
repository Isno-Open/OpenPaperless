# Free (Freebox)

| | |
|---|---|
| Identifiant | `free` |
| Site | espace abonné Freebox, `subscribe.free.fr` puis `adsl.free.fr` |
| Identifiants | `FREE_LOGIN` (identifiant `fbx...`), `FREE_PASSWORD` |
| Code par SMS | non |
| Historique | tout le compte (78 factures, de juillet 2020 à décembre 2026 sur le compte d'essai) |
| Données lues | date d'émission, date limite de paiement et montant TTC, lus dans le PDF |
| État | validé le 2026-12-10 |

Free Mobile a un autre espace client, donc un autre connecteur.

## Parcours

### 1. Connexion

Le formulaire demande l'identifiant Freebox (`fbx` suivi de chiffres) et le mot de passe.
Un identifiant refusé laisse la page sur `/login` : le connecteur s'arrête en erreur
« identifiant ou mot de passe refusé », sans réessayer.

![Page de connexion de l'espace abonné Freebox](img/free-01-connexion.png)

### 2. Accueil

L'accueil montre les cinq dernières factures. Il contient aussi, dans des blocs repliés,
le lien de **toutes** les factures du compte : c'est là que le connecteur prend la liste
complète.

![Accueil de l'espace abonné, données personnelles masquées](img/free-02-accueil.png)

### 3. Mes factures

Cette page n'affiche que les deux dernières années, mais avec le montant de chaque
facture. Le connecteur y lit les montants et les associe aux factures par leur numéro.

![Liste des factures avec leur montant](img/free-03-factures.png)

### 4. Téléchargement

Chaque facture est un lien `facture_pdf.pl?...&mois=AAAAMM&no_facture=N`, téléchargé
avec la session ouverte.

### 5. Lecture du PDF

La liste du site ne donne que le mois, et le montant sur deux ans seulement. Le PDF, lui,
porte tout. Le connecteur lit sa première page, dans les deux mises en page que Free a
utilisées :

| Mise en page | Date d'émission | Échéance | Montant TTC |
|---|---|---|---|
| depuis 2023 | « n°… du 02 Décembre 2026 » | « Somme à payer le 04 Décembre 2026 » | sur la même ligne |
| 2020 à 2022 | « Facture n°… du 02 Juillet 2020 » | « Date limite de paiement le 04 Juillet 2020 » | première colonne de « Total facture » |

Vérifié sur les 78 factures du compte d'essai : les 78 donnent les trois valeurs.

## Ce qui arrive dans Paperless

- titre : `Free 2026-12 n° 1000000002` ;
- correspondant : Free ; type : Facture ; étiquette : Abonnements ;
- date : la date d'émission de la facture ;
- champs : Numéro de facture, Montant, Échéance.
