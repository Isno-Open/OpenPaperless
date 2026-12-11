"""Constantes de l'intégration OpenPaperless."""

from __future__ import annotations

from datetime import timedelta
from enum import StrEnum

DOMAIN = "openpaperless"

CONF_URL = "url"
CONF_TOKEN = "token"
CONF_NOTIFY_CODE = "notify_code"
CONF_DASHBOARD = "dashboard"

SCAN_INTERVAL = timedelta(minutes=2)
"""Assez court pour voir une demande de code arriver. Ne lit que l'API du service : aucun site
n'est contacté, le service décide seul quand passer chez chaque fournisseur."""

EVENT_NEW_INVOICE = f"{DOMAIN}_new_invoice"
EVENT_CODE_REQUESTED = f"{DOMAIN}_code_requested"

CARD_URL = f"/{DOMAIN}/openpaperless-card.js"
"""Adresse de la carte de l'intégration (www/openpaperless-card.js, engendré par frontend/)."""

DASHBOARD_URL = "openpaperless-factures"
DASHBOARD_ID = "openpaperless_factures"
DASHBOARD_ICON = "mdi:receipt-text-outline"

STATISTIC_TOTAL = "depenses"
"""Identifiant (après « openpaperless: ») de l'historique mensuel de toutes les dépenses."""
CURRENCY = "EUR"


class ConnectorStatus(StrEnum):
    """État d'un connecteur, tel que le capteur l'affiche."""

    ok = "ok"
    error = "error"
    code_needed = "code_needed"
    running = "running"
    never = "never"
    disabled = "disabled"
    unconfigured = "unconfigured"


class Flow(StrEnum):
    """Sens de l'argent, tel que l'API du service l'écrit."""

    expense = "expense"
    income = "income"
