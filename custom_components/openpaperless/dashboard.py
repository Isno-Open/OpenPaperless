"""Tableau de bord « Factures », créé et tenu à jour par l'intégration, sans rien à configurer.

Il est rebâti à chaque relevé depuis le registre des entités : un fournisseur ajouté y entre
tout seul, une entité renommée y garde sa place. Il n'est réécrit que s'il a changé.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from homeassistant.components import frontend
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.dashboard import LovelaceStorage
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DASHBOARD_ICON, DASHBOARD_ID, DASHBOARD_URL
from .entity import SUMMARY_DEVICE

TITLE = "Factures"
TABLE_VIEW = "mois"
MONTH_VIEW = "mois-"
"""Sous-page d'un mois : « mois-2026-12 »."""

CARD = "custom:openpaperless-card"
"""La carte de l'intégration (frontend/src/card.ts), livrée et chargée avec elle."""


class View(StrEnum):
    """Les vues de la carte ; mêmes valeurs que VIEW dans frontend/src/card.ts."""

    month = "month"
    upcoming = "upcoming"
    recent = "recent"
    table = "table"
    chart = "chart"
    detail = "detail"


SUMMARY_LABELS = (
    ("month_total", "Dépenses du mois"),
    ("forecast_month", "Prévision du mois"),
    ("due_30d", "À payer sous 30 jours"),
    ("next_amount", "Prochain prélèvement"),
    ("next_provider", "Chez"),
    ("next_date", "Le"),
    ("total_12m", "Sur 12 mois"),
    ("income_month", "Locatif du mois"),
)
RENTAL_KEY = "income_month"


def build_config(
    entities: dict[tuple[str, str], str],
    providers: list[tuple[str, str]],
    months: list[tuple[str, str]] = (),
    rental: bool = False,
) -> dict:
    """La configuration du tableau de bord. `entities` : (appareil, clé) → entity_id.

    `months` : (clé « 2026-12 », libellé) des mois du tableau croisé ; chacun a sa sous-page,
    que son nom ouvre.

    Fonction pure : la forme de chaque carte de fournisseur est la même, seul le contenu change.
    """

    def e(device: str, key: str) -> str | None:
        return entities.get((device, key))

    lists = e(SUMMARY_DEVICE, "month_total") or ""
    month_path = f"/{DASHBOARD_URL}/{MONTH_VIEW}"

    def card(view: View, title: str | None = None, **extra: str) -> dict[str, Any]:
        """La carte de l'intégration : seul le contenu (la vue) varie d'une carte à l'autre."""
        out: dict[str, Any] = {"type": CARD, "entity": lists, "view": view.value, "month_path": month_path, **extra}
        return out | ({"title": title} if title else {})

    # Libellés courts : le nom de l'appareil (« Factures ») est déjà le titre de la carte.
    # « Locatif du mois » seulement s'il y a du locatif (un connecteur de gestion locative).
    shown = [(k, label) for k, label in SUMMARY_LABELS if rental or k != RENTAL_KEY]
    figures = [{"entity": x, "name": label} for key, label in shown if (x := e(SUMMARY_DEVICE, key))]
    overview: list[dict[str, Any]] = [
        {"type": "entities", "title": "Ce mois-ci", "entities": figures},
        card(View.month, "Dépenses du mois"),
        card(View.upcoming, "À payer"),
        card(View.chart, "Dépenses par mois"),
        card(View.recent, "Dernières factures"),
    ]
    # Un calendrier par fournisseur : une couleur chacun, et chacun se masque.
    if calendars := [x for cid, _ in providers if (x := e(cid, "calendar"))]:
        overview.append(
            {"type": "calendar", "title": "Échéances", "entities": calendars, "initial_view": "dayGridMonth"}
        )
    cards = [
        {
            "type": "entities",
            "title": name,
            "entities": [
                x
                for x in (
                    e(cid, k)
                    for k in (
                        "status",
                        "last_amount",
                        "last_date",
                        "last_due",
                        "total_12m",
                        "last_run",
                        "next_check",
                        "notify_new",
                        "fetch",
                        "code",
                    )
                )
                if x
            ],
        }
        for cid, name in providers
    ]
    # Où partent les notifications : une liste, en tête des fournisseurs et de leurs interrupteurs.
    if target := e(SUMMARY_DEVICE, "notify_target"):
        cards = [{"type": "entities", "title": "Notifications", "entities": [target]}, *cards]
    return {
        "title": TITLE,
        "views": [
            {"title": "Vue d'ensemble", "path": "vue", "icon": "mdi:cash-multiple", "cards": overview},
            {
                "title": "Mois par mois",
                "path": TABLE_VIEW,
                "icon": "mdi:table",
                "type": "panel",
                "cards": [card(View.table)],
            },
            {"title": "Fournisseurs", "path": "fournisseurs", "icon": "mdi:domain", "cards": cards},
            *(
                {
                    "title": label.capitalize(),
                    "path": f"{MONTH_VIEW}{key}",
                    "subview": True,
                    "back_path": f"/{DASHBOARD_URL}/{TABLE_VIEW}",
                    "cards": [card(View.detail, month=key)],
                }
                for key, label in months
            ),
        ],
    }


def _dashboard(hass: HomeAssistant) -> LovelaceStorage:
    dashboards = hass.data[LOVELACE_DATA].dashboards
    if DASHBOARD_URL not in dashboards:
        dashboards[DASHBOARD_URL] = LovelaceStorage(
            hass, {"id": DASHBOARD_ID, "url_path": DASHBOARD_URL, "mode": "storage", "title": TITLE}
        )
        frontend.async_register_built_in_panel(
            hass,
            "lovelace",
            sidebar_title=TITLE,
            sidebar_icon=DASHBOARD_ICON,
            frontend_url_path=DASHBOARD_URL,
            config={"mode": "storage"},
            update=True,
        )
    return dashboards[DASHBOARD_URL]


async def async_update_dashboard(
    hass: HomeAssistant,
    entry_id: str,
    providers: list[tuple[str, str]],
    months: list[tuple[str, str]],
    rental: bool,
) -> None:
    registry = er.async_get(hass)
    prefix = f"{entry_id}_"
    entities: dict[tuple[str, str], str] = {}
    for ent in er.async_entries_for_config_entry(registry, entry_id):
        # unique_id = <entrée>_<appareil>_<clé> : un identifiant de connecteur n'a jamais de
        # « _ » (« eau-idf »), la clé peut en avoir (« last_amount ») : on coupe au premier.
        device, _, key = ent.unique_id.removeprefix(prefix).partition("_")
        entities[(device, key)] = ent.entity_id
    config = build_config(entities, providers, months, rental)
    dashboard = _dashboard(hass)
    try:
        current = await dashboard.async_load(False)
    except Exception:  # noqa: BLE001 : tableau pas encore créé
        current = None
    if current != config:
        await dashboard.async_save(config)


def async_remove_dashboard(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, DASHBOARD_URL, warn_if_unknown=False)
    hass.data[LOVELACE_DATA].dashboards.pop(DASHBOARD_URL, None)
