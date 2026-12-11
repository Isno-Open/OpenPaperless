"""Tableau de bord « Factures », créé et tenu à jour par l'intégration, sans rien à configurer.

Il est rebâti à chaque relevé depuis le registre des entités : un fournisseur ajouté y entre
tout seul, une entité renommée y garde sa place. Il n'est réécrit que s'il a changé.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import frontend
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.dashboard import LovelaceStorage
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DASHBOARD_ICON, DASHBOARD_ID, DASHBOARD_URL, DOMAIN, STATISTIC_TOTAL
from .entity import SUMMARY_DEVICE

TITLE = "Factures"

# Tableaux en Markdown, lus dans les attributs du capteur « Dépenses du mois ».
UPCOMING_MD = """{%- set rows = state_attr('ENTITY', 'a_venir') or [] -%}
{%- if rows -%}
| Échéance | Fournisseur | Montant | |
|:--|:--|--:|:--|
{%- for r in rows %}
| {{ as_timestamp(r.echeance) | timestamp_custom('%d/%m') }} | {{ r.fournisseur }} | {{ '%.2f' | format(r.montant) | replace('.', ',') }} € | {% if r.pdf %}[PDF]({{ r.pdf }}){% endif %} |
{%- endfor %}
{%- else -%}
Rien à payer dans les 60 jours.
{%- endif -%}"""

MONTHS_MD = """| Mois | Dépenses | Revenus |
|:--|--:|--:|
{%- for m in state_attr('ENTITY', 'mois') or [] %}
| {{ m.mois }} | {{ '%.2f' | format(m.depenses) | replace('.', ',') }} € | {{ '%.2f' | format(m.revenus) | replace('.', ',') }} € |
{%- endfor %}"""

RECENT_MD = """| Date | Fournisseur | Montant | |
|:--|:--|--:|:--|
{%- for r in (state_attr('ENTITY', 'dernieres') or [])[:30] %}
| {{ as_timestamp(r.date) | timestamp_custom('%d/%m/%Y') }} | {{ r.fournisseur }} | {% if r.montant is not none %}{{ '%.2f' | format(r.montant) | replace('.', ',') }} €{% endif %} | {% if r.pdf %}[PDF]({{ r.pdf }}){% endif %} |
{%- endfor %}"""


SUMMARY_LABELS = (
    ("month_total", "Dépenses du mois"),
    ("due_30d", "À payer sous 30 jours"),
    ("next_amount", "Prochain prélèvement"),
    ("next_provider", "Chez"),
    ("next_date", "Le"),
    ("total_12m", "Sur 12 mois"),
    ("income_month", "Revenus du mois"),
)


def build_config(entities: dict[tuple[str, str], str], providers: list[tuple[str, str]], statistics: list[str]) -> dict:
    """La configuration du tableau de bord. `entities` : (appareil, clé) → entity_id.

    Fonction pure : la forme de chaque carte de fournisseur est la même, seul le contenu change.
    """

    def e(device: str, key: str) -> str | None:
        return entities.get((device, key))

    lists = e(SUMMARY_DEVICE, "month_total") or ""
    # Libellés courts : le nom de l'appareil (« Factures ») est déjà le titre de la carte.
    figures = [{"entity": x, "name": label} for key, label in SUMMARY_LABELS if (x := e(SUMMARY_DEVICE, key))]
    overview: list[dict[str, Any]] = [
        {"type": "entities", "title": "Ce mois-ci", "entities": figures},
        {"type": "markdown", "title": "À payer", "content": UPCOMING_MD.replace("ENTITY", lists)},
        {
            "type": "statistics-graph",
            "title": "Dépenses par mois",
            "entities": [f"{DOMAIN}:{STATISTIC_TOTAL}"],
            "chart_type": "bar",
            "period": "month",
            "stat_types": ["change"],
            "days_to_show": 400,
        },
        {
            "type": "statistics-graph",
            "title": "Par fournisseur",
            "entities": statistics,
            "chart_type": "bar",
            "period": "month",
            "stat_types": ["change"],
            "days_to_show": 400,
        },
        {"type": "markdown", "title": "Mois par mois", "content": MONTHS_MD.replace("ENTITY", lists)},
        {"type": "markdown", "title": "Dernières factures", "content": RECENT_MD.replace("ENTITY", lists)},
    ]
    if cal := e(SUMMARY_DEVICE, "calendar"):
        overview.append({"type": "calendar", "title": "Échéances", "entities": [cal], "initial_view": "dayGridMonth"})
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
                        "fetch",
                        "code",
                    )
                )
                if x
            ],
        }
        for cid, name in providers
    ]
    return {
        "title": TITLE,
        "views": [
            {"title": "Vue d'ensemble", "path": "vue", "icon": "mdi:cash-multiple", "cards": overview},
            {"title": "Fournisseurs", "path": "fournisseurs", "icon": "mdi:domain", "cards": cards},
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
    hass: HomeAssistant, entry_id: str, providers: list[tuple[str, str]], statistics: list[str]
) -> None:
    registry = er.async_get(hass)
    prefix = f"{entry_id}_"
    entities: dict[tuple[str, str], str] = {}
    for ent in er.async_entries_for_config_entry(registry, entry_id):
        # unique_id = <entrée>_<appareil>_<clé> : un identifiant de connecteur n'a jamais de
        # « _ » (« eau-idf »), la clé peut en avoir (« last_amount ») : on coupe au premier.
        device, _, key = ent.unique_id.removeprefix(prefix).partition("_")
        entities[(device, key)] = ent.entity_id
    config = build_config(entities, providers, statistics)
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
