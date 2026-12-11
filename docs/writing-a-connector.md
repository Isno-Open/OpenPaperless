# Ajouter un fournisseur

Un fournisseur, c'est un **connecteur** : une classe Python qui sait se connecter à son
espace client, lister ses factures et télécharger leurs PDF. Le reste vient tout seul :
le service le planifie, la page Connecteurs de Paperless lui donne sa carte (identifiants,
classement, code), Home Assistant lui crée son appareil, son calendrier et sa ligne dans le
tableau de bord. Aucun autre fichier à toucher.

Pas développeur ? Ouvrez une issue « Proposer un fournisseur » : le nom du site, ce qu'il
demande à la connexion (code SMS, courriel, application) et où sont les factures.

## 1. Explorer le site

Avant d'écrire une ligne, faites le parcours à la main, navigateur ouvert sur les outils de
développement (onglet Réseau) :

- **la connexion** : les champs, le bouton, ce qui arrive après (code par SMS ou courriel,
  case « faire confiance à cet appareil ») ;
- **la liste des factures** : souvent une requête JSON que la page appelle elle-même. La
  rejouer vaut mieux qu'imiter des clics (Citya, Engie, Bouygues Telecom le font) ;
- **le PDF** : son adresse, et ce qu'il dit (montant, date, échéance) ;
- **une API officielle**, si elle existe : elle passe avant le navigateur (OVHcloud).

Les pages de `docs/connectors/` racontent chacune un parcours réel, pièges compris : c'est
le meilleur point de départ.

## 2. Écrire la classe

Dans `src/openpaperless/connectors/<fournisseur>.py` :

```python
from ..connector import Category, Connector, Invoice, LoginError, parse_amount, pdf_text

LOGIN_URL = "https://exemple.fr/connexion"
INVOICES_URL = "https://exemple.fr/espace-client/factures"


class Exemple(Connector):
    id = "exemple"                 # stable, sans « _ » ; préfixe des variables EXEMPLE_LOGIN...
    name = "Exemple"               # correspondant dans Paperless, appareil dans Home Assistant
    category = Category.subscriptions
    portal = INVOICES_URL          # lien « espace client » du tableau de bord
    # document_type = "Avoir"      # si ce ne sont pas des factures
    # flow = Flow.income           # si l'argent revient (comptes rendus de gérance)
    # credentials = ("login", "password")   # ce que l'utilisateur saisit (défaut)

    async def login(self, page):
        await page.goto(INVOICES_URL)
        if "/connexion" not in page.url:
            return                                  # session gardée encore valable
        await page.fill("#email", self.creds["login"])
        await page.fill("#password", self.creds["password"])
        await self.trust_device(page)               # obligatoire : un test le vérifie
        await page.click("button[type=submit]")
        if await page.locator("#code").count():
            code = await self.code("Code reçu par SMS :")   # demandé dans la page Connecteurs
            await page.fill("#code", code)
            await page.click("button[type=submit]")
        if "/connexion" in page.url:
            raise LoginError("exemple : identifiants refusés")

    async def list_invoices(self, page):
        r = await page.request.get("https://exemple.fr/api/factures")
        return [
            Invoice(number=f["id"], issued=..., url=f["pdf"], amount=parse_amount(f["montant"]))
            for f in await r.json()
        ]                                           # la plus récente en premier

    # Facultatif : ce que seul le PDF dit (date exacte, échéance, montant).
    # def enrich(self, invoice, pdf):
    #     text = pdf_text(pdf)
    #     ...
```

Puis l'ajouter au registre, `src/openpaperless/connectors/__init__.py`.

Les règles que les essais font respecter :

- **Un code se demande dans la page Connecteurs** (`await self.code(...)`), jamais ailleurs.
- **« Faire confiance à cet appareil »** est coché partout où le site le propose
  (`await self.trust_device(...)`) : un code saisi une fois doit servir longtemps.
- **Rien de décrit en dur ailleurs** : tout ce qui concerne le fournisseur vit dans sa
  classe (identité, adresses, type de document, sens de l'argent, espace client).
- **Un avoir a un montant négatif**, même quand le site l'écrit sans signe.
- **Si la lecture des PDF change** après coup, augmenter `reading` : le service relira
  lui-même les documents déjà rangés et corrigera leur montant.

## 3. L'éprouver

Une fois, dans le dépôt :

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e . && playwright install chromium
```

Puis :

```sh
OPENPAPERLESS_DATA=/tmp/op-data \
OPENPAPERLESS_CONNECTORS=exemple EXEMPLE_LOGIN=... EXEMPLE_PASSWORD=... \
OPENPAPERLESS_SCREENSHOTS=/tmp/shots \
  python -m openpaperless --dry-run
```

(`OPENPAPERLESS_DATA` : hors conteneur, le dossier de données par défaut `/data` n'existe pas.)

`--dry-run` liste ce que le connecteur trouve, sans rien déposer ;
`OPENPAPERLESS_SCREENSHOTS` garde une capture de chaque étape (indispensable quand un site
répond autre chose que prévu). Ensuite `--once --limit 3` dépose les trois plus anciennes
factures, pour vérifier le rangement dans Paperless.

En ligne de commande, personne ne peut saisir de code : un site qui en demande un s'éprouve
par le service, avec la page Connecteurs de Paperless (ou le champ « Code de sécurité » de
Home Assistant) pour le taper.

## 4. Ce que la PR contient

- la classe et son entrée au registre ;
- ses **essais** dans `tests/` : au moins la lecture de la liste (une réponse du site,
  anonymisée, en donnée d'essai) et celle du PDF si `enrich` existe. Chaque règle se vérifie
  en cassant volontairement le code : un essai qui ne sait pas échouer ne protège rien ;
- sa **page** `docs/connectors/<id>.md`, avec les captures du parcours, **floutées** (aucun
  nom, adresse, numéro de client, montant réel). Un essai refuse un connecteur sans page ;
- sa ligne dans le tableau des connecteurs du README.

`pytest` et `ruff check src tests` doivent passer.
