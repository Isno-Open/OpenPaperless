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
TABLE_VIEW = "mois"
MONTH_VIEW = "mois-"
"""Sous-page d'un mois : « mois-2026-12 »."""

# Tableaux lus dans les attributs du capteur « Dépenses du mois ». En HTML et non en Markdown :
# un tableau Markdown garde sa largeur naturelle et reste collé à gauche de la carte, alors que
# l'attribut width (que la carte Markdown de Home Assistant laisse passer) lui fait prendre
# toute la largeur. Pas de ligne vide dans un tableau : elle couperait le bloc HTML.
MONEY = "{{ '%.2f' | format(VALUE) | replace('.', ',') }} €"
PDF_LINK = '{% if r.pdf %}<a href="{{ r.pdf }}" target="_blank">PDF</a>{% endif %}'


def money(value: str) -> str:
    return MONEY.replace("VALUE", value)


UPCOMING_MD = (
    """{%- set rows = state_attr('ENTITY', 'a_venir') or [] -%}
{%- if rows -%}
<table width="100%"><tr><th align="left">Échéance</th><th align="left">Fournisseur</th><th align="right">Montant</th><th></th></tr>
{%- for r in rows %}
<tr><td>{{ as_timestamp(r.echeance) | timestamp_custom('%d/%m') }}</td><td>{{ r.fournisseur }}</td><td align="right">"""
    + money("r.montant")
    + """</td><td align="right">"""
    + PDF_LINK
    + """</td></tr>
{%- endfor %}
</table>
{%- else -%}
Rien à payer pour l'instant.
{%- endif -%}"""
)

# Une carte garde une hauteur fixe : la carte Markdown n'a pas d'ascenseur (Home Assistant
# retire style et overflow). Les dernières lignes seulement, et un lien vers la page entière.
CARD_ROWS = 8
RECENT_ROWS = 10

THIS_MONTH_MD = (
    """{%- set rows = state_attr('ENTITY', 'ce_mois') or [] -%}
{%- set key = ((state_attr('ENTITY', 'tableau') or {}).get('mois') or [{}])[0].get('cle') -%}
{%- if rows -%}
<table width="100%"><tr><th align="left">Date</th><th align="left">Fournisseur</th><th align="right">Montant</th><th></th></tr>
{%- for r in rows[-CARD_ROWS:] %}
<tr><td>{{ as_timestamp(r.date) | timestamp_custom('%d/%m') }}</td><td>{{ r.fournisseur }}</td><td align="right">"""
    + money("r.montant")
    + """</td><td align="right">"""
    + PDF_LINK
    + """</td></tr>
{%- endfor %}
<tr><th align="left" colspan="2">Total</th><th align="right">"""
    + money("rows | sum(attribute='montant')")
    + """</th><th></th></tr>
</table>
{%- if key %}
<a href="MONTH_PATH{{ key }}">Tout le mois ({{ rows | count }} factures) →</a>
{%- endif %}
{%- else -%}
Aucune dépense ce mois-ci.
{%- endif -%}"""
)

# Tableau croisé : une ligne par fournisseur, une colonne par mois (le plus récent à gauche),
# comme un tableau de budget. Le nom d'un mois et son total ouvrent la page de ce mois ;
# chaque montant ouvre son PDF. « ≈ » : facture attendue ce mois-ci, à son montant habituel.
CELL = (
    """{% for x in m.cellules.get(f, []) %}{% if not loop.first %}<br>{% endif %}{% if x.pdf %}<a href="{{ x.pdf }}" target="_blank">"""
    + money("x.montant")
    + """</a>{% else %}"""
    + money("x.montant")
    + """{% endif %}{% endfor %}{% if f in m.prevu %}<i>≈ """
    + money("m.prevu[f]")
    + """</i>{% endif %}"""
)
TABLE_MD = (
    """{%- set t = state_attr('ENTITY', 'tableau') -%}
{%- if t -%}
<table width="100%"><tr><th align="left">Fournisseur</th>{% for m in t.mois %}<th align="right"><a href="MONTH_PATH{{ m.cle }}">{{ m.libelle }}</a></th>{% endfor %}</tr>
{%- for f in t.fournisseurs %}
<tr><td>{% if t.liens.get(f) %}<a href="{{ t.liens[f] }}" target="_blank">{{ f }}</a>{% else %}{{ f }}{% endif %}</td>{% for m in t.mois %}<td align="right">"""
    + CELL
    + """</td>{% endfor %}</tr>
{%- endfor %}
<tr><th align="left">Total</th>{% for m in t.mois %}<td align="right"><a href="MONTH_PATH{{ m.cle }}"><b>"""
    + money("m.total")
    + """</b></a>{% if m.prevision is not none %}<br><i>≈ """
    + money("m.prevision")
    + """</i>{% endif %}</td>{% endfor %}</tr>
{%- if t.locatif %}
<tr><th align="left">Locatif</th>{% for m in t.mois %}<td align="right">{% if m.locatif %}"""
    + money("m.locatif")
    + """{% endif %}</td>{% endfor %}</tr>
{%- endif %}
</table>
<i>Un fournisseur ouvre son espace client, un mois ou son total le détail du mois. ≈ : facture attendue ce mois-ci et pas encore arrivée, à son montant habituel.</i>
{%- endif -%}"""
)


# Sous-page d'un mois : toutes ses factures, son total, le locatif et la prévision.
MONTH_MD = (
    """{%- set m = (state_attr('ENTITY', 'tableau') or {}).get('mois', []) | selectattr('cle', 'eq', 'KEY') | first -%}
{%- if m -%}
<table width="100%"><tr><th align="left">Date</th><th align="left">Fournisseur</th><th align="right">Montant</th><th align="left">Échéance</th><th></th></tr>
{%- for r in m.documents if not r.locatif %}
<tr><td>{{ as_timestamp(r.date) | timestamp_custom('%d/%m') }}</td><td>{{ r.fournisseur }}</td><td align="right">{% if r.montant is not none %}"""
    + money("r.montant")
    + """{% endif %}</td><td>{% if r.echeance %}{{ as_timestamp(r.echeance) | timestamp_custom('%d/%m') }}{% endif %}</td><td align="right">"""
    + PDF_LINK
    + """</td></tr>
{%- endfor %}
{%- for f, x in m.prevu.items() %}
<tr><td></td><td>{{ f }}</td><td align="right"><i>≈ """
    + money("x")
    + """</i></td><td><i>attendue</i></td><td></td></tr>
{%- endfor %}
<tr><th align="left" colspan="2">Total</th><th align="right">"""
    + money("m.total")
    + """</th><th align="left" colspan="2">{% if m.prevision is not none %}<i>≈ """
    + money("m.prevision")
    + """ prévus</i>{% endif %}</th></tr>
</table>
{%- for r in m.documents if r.locatif %}
{%- if loop.first %}

<b>Locatif</b>
<table width="100%">
{%- endif %}
<tr><td>{{ as_timestamp(r.date) | timestamp_custom('%d/%m') }}</td><td>{{ r.fournisseur }}</td><td align="right">"""
    + money("r.montant")
    + """</td><td align="right">"""
    + PDF_LINK
    + """</td></tr>
{%- if loop.last %}
</table>
{%- endif %}
{%- endfor %}
{%- else -%}
Ce mois n'est plus dans le tableau.
{%- endif -%}"""
)

RECENT_MD = (
    """<table width="100%"><tr><th align="left">Date</th><th align="left">Fournisseur</th><th align="right">Montant</th><th></th></tr>
{%- for r in (state_attr('ENTITY', 'dernieres') or [])[:RECENT_ROWS] %}
<tr><td>{{ as_timestamp(r.date) | timestamp_custom('%d/%m/%Y') }}</td><td>{{ r.fournisseur }}</td><td align="right">{% if r.montant is not none %}"""
    + money("r.montant")
    + """{% endif %}</td><td align="right">"""
    + PDF_LINK
    + """</td></tr>
{%- endfor %}
</table>
<a href="TABLE_PATH">Tous les mois →</a>"""
)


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


def build_config(
    entities: dict[tuple[str, str], str],
    providers: list[tuple[str, str]],
    statistics: list[str],
    months: list[tuple[str, str]] = (),
) -> dict:
    """La configuration du tableau de bord. `entities` : (appareil, clé) → entity_id.

    `months` : (clé « 2026-12 », libellé) des mois du tableau croisé ; chacun a sa sous-page,
    que son nom et son total ouvrent.

    Fonction pure : la forme de chaque carte de fournisseur est la même, seul le contenu change.
    """

    def e(device: str, key: str) -> str | None:
        return entities.get((device, key))

    lists = e(SUMMARY_DEVICE, "month_total") or ""
    # Libellés courts : le nom de l'appareil (« Factures ») est déjà le titre de la carte.
    figures = [{"entity": x, "name": label} for key, label in SUMMARY_LABELS if (x := e(SUMMARY_DEVICE, key))]
    overview: list[dict[str, Any]] = [
        {"type": "entities", "title": "Ce mois-ci", "entities": figures},
        {
            "type": "markdown",
            "title": "Dépenses du mois",
            "content": THIS_MONTH_MD.replace("ENTITY", lists)
            .replace("CARD_ROWS", str(CARD_ROWS))
            .replace("MONTH_PATH", f"/{DASHBOARD_URL}/{MONTH_VIEW}"),
        },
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
        {
            "type": "markdown",
            "title": "Dernières factures",
            "content": RECENT_MD.replace("ENTITY", lists)
            .replace("RECENT_ROWS", str(RECENT_ROWS))
            .replace("TABLE_PATH", f"/{DASHBOARD_URL}/{TABLE_VIEW}"),
        },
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
                "cards": [
                    {
                        "type": "markdown",
                        "content": TABLE_MD.replace("ENTITY", lists).replace(
                            "MONTH_PATH", f"/{DASHBOARD_URL}/{MONTH_VIEW}"
                        ),
                    }
                ],
            },
            {"title": "Fournisseurs", "path": "fournisseurs", "icon": "mdi:domain", "cards": cards},
            *(
                {
                    "title": label.capitalize(),
                    "path": f"{MONTH_VIEW}{key}",
                    "subview": True,
                    "back_path": f"/{DASHBOARD_URL}/{TABLE_VIEW}",
                    "cards": [{"type": "markdown", "content": MONTH_MD.replace("ENTITY", lists).replace("KEY", key)}],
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
    statistics: list[str],
    months: list[tuple[str, str]],
) -> None:
    registry = er.async_get(hass)
    prefix = f"{entry_id}_"
    entities: dict[tuple[str, str], str] = {}
    for ent in er.async_entries_for_config_entry(registry, entry_id):
        # unique_id = <entrée>_<appareil>_<clé> : un identifiant de connecteur n'a jamais de
        # « _ » (« eau-idf »), la clé peut en avoir (« last_amount ») : on coupe au premier.
        device, _, key = ent.unique_id.removeprefix(prefix).partition("_")
        entities[(device, key)] = ent.entity_id
    config = build_config(entities, providers, statistics, months)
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
