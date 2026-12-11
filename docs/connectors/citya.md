# Citya (copropriétaire, MyCitya)

| | |
|---|---|
| Identifiant | `citya` |
| Site | MyCitya, `www.citya.com/mycitya` puis `my.citya.com/V5` |
| Identifiants | `CITYA_LOGIN` (adresse email), `CITYA_PASSWORD` |
| Code | **oui** : code de connexion par courriel à chaque nouvel appareil, valable 5 minutes |
| Documents | appels de fonds et décomptes de charges du syndic (22 sur le compte d'essai, d'avril 2023 à janvier 2027) |
| Types dans Paperless | « Appel de fonds », « Décompte de charges » (un type par document) |
| Données lues | date d'émission et montant à payer (PDF), échéance (nom du document) |
| État | inventaire et téléchargement validés le 2026-12-10 ; dépôt par le service à valider |

## Parcours

### 1. Connexion et code

Adresse email et mot de passe, puis, la première fois, un **code de connexion envoyé par
courriel**. Le connecteur s'arrête et le demande dans la page Connecteurs ; il le saisit
dans les six cases du site. La session est gardée : les passages suivants ne redemandent
pas de code tant qu'elle vaut.

![Page du code de connexion, adresse masquée](img/citya-02-code.png)

### 2. Documents du copropriétaire

L'espace est une application AngularJS. Le connecteur n'imite pas les clics dans
l'arborescence : il lit la même API que le site (`webservice/gedservice/`) :

| Appel | Rôle |
|---|---|
| `GetEntityContentServlet` | l'arborescence du copropriétaire |
| `SearchArborescenceContentServlet` | les documents d'un dossier, 100 par page |
| `getFileByFTPServlet?emplacement=...` | le PDF, comme le bouton « Télécharger » |

![Liste des documents du copropriétaire, nom masqué](img/citya-07-liste.png)

### 3. Dates et montant

- échéance : le nom du document commence par sa date (`20270101 - Appels de Fonds ...`) ;
- date d'émission : « VILLENEUVE le 08/12/2026 » dans le PDF ;
- montant : « TOTAL A PAYER » (ou « Montant de l'appel de fonds »).

## Ce qui arrive dans Paperless

- titre : `Citya 2026-12 n° 20270101000A...` ;
- correspondant : Citya ; type : Appel de fonds ou Décompte de charges ; étiquette : Logement ;
- date : la date d'émission ; champs : Numéro, Montant, Échéance.
