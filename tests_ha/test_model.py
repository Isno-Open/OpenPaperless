"""Calculs purs de l'intégration."""

from datetime import date

from custom_components.openpaperless.const import ConnectorStatus, Flow
from custom_components.openpaperless.dashboard import build_config
from custom_components.openpaperless.model import (
    Document,
    Expected,
    connector_status,
    month_expenses,
    month_table,
    monthly_sums,
    new_documents,
    succeeded,
    to_pay,
)


def doc(n, issued, amount, connector="free", flow=Flow.expense, due=None):
    return Document(connector, connector.title(), flow, n, issued, due, amount, None)


def test_monthly_sums_fill_empty_months_and_skip_income():
    docs = [
        doc("a", date(2026, 10, 2), 10.0),
        doc("b", date(2026, 12, 2), 20.5),
        doc("c", date(2026, 12, 5), -4.5),  # avoir
        doc("r", date(2026, 11, 3), 800.0, "afedim", Flow.income),  # revenu : pas une dépense
    ]
    assert monthly_sums(docs) == [
        (date(2026, 10, 1), 10.0, 10.0),
        (date(2026, 11, 1), 0.0, 10.0),
        (date(2026, 12, 1), 16.0, 26.0),
    ]
    assert monthly_sums(docs, "afedim") == []


def test_first_reading_announces_nothing():
    docs = [doc("a", date(2026, 12, 2), 1.0), doc("b", date(2026, 12, 3), 2.0)]
    assert new_documents(docs, None, {"free"}) == []
    assert [d.number for d in new_documents(docs, {"free:a"}, {"free"})] == ["b"]


def test_the_history_of_a_provider_configured_later_is_not_new():
    """Son premier passage dépose tout son historique : rien à annoncer. Sa facture suivante l'est."""
    seen = {"free:a"}
    history = [doc("e1", date(2025, 1, 2), 1.0, connector="engie"), doc("e2", date(2025, 2, 2), 1.0, connector="engie")]
    assert new_documents([doc("a", date(2026, 12, 2), 1.0), *history], seen, {"free"}) == []
    seen |= {d.key for d in history}
    later = doc("e3", date(2026, 12, 2), 1.0, connector="engie")
    assert new_documents([*history, later], seen, {"free", "engie"}) == [later]


def test_the_first_invoice_of_a_provider_already_in_place_is_new():
    """Compte tout juste ouvert : un passage réussi, aucun document. Sa première facture est neuve."""
    first = doc("n1", date(2026, 12, 2), 1.0, connector="engie")
    assert new_documents([first], set(), {"engie"}) == [first]
    assert succeeded({"engie": {"last_run": {"ok": True}}, "free": {"last_run": {"ok": False}}, "ovh": {}}) == {"engie"}


def test_connector_status_most_urgent_first():
    base = {"configured": True, "enabled": True, "last_run": {"ok": True}}
    assert connector_status(base) == ConnectorStatus.ok
    assert connector_status({**base, "last_run": {"ok": False}}) == ConnectorStatus.error
    assert connector_status({**base, "running": True, "code_prompt": "Code ?"}) == ConnectorStatus.code_needed
    assert connector_status({**base, "configured": False}) == ConnectorStatus.unconfigured
    assert connector_status({**base, "last_run": None}) == ConnectorStatus.never


def test_every_provider_card_has_the_same_shape():
    """Un composant : seul le contenu varie d'un fournisseur à l'autre."""
    keys = ("status", "last_amount", "last_date", "last_due", "total_12m", "last_run", "fetch", "code")
    entities = {(cid, k): f"sensor.{cid}_{k}" for cid in ("free", "eau-idf") for k in keys}
    config = build_config(entities, [("free", "Free"), ("eau-idf", "Eau")])
    cards = next(v for v in config["views"] if v["path"] == "fournisseurs")["cards"]
    assert [c["title"] for c in cards] == ["Free", "Eau"]
    assert [len(c["entities"]) for c in cards] == [len(keys), len(keys)]
    assert {c["type"] for c in cards} == {"entities"}


def test_a_credit_is_not_to_pay():
    today = date(2026, 12, 11)
    docs = [
        doc("e", date(2026, 12, 1), -10.33, "engie", due=date(2026, 12, 15)),  # avoir remboursé le 15
        doc("c", date(2026, 12, 8), 548.10, "citya", due=date(2027, 1, 1)),
        doc("f", date(2026, 12, 2), 49.99, due=date(2026, 12, 4)),  # échéance passée
        doc("l", date(2026, 12, 2), 9.0, due=date(2027, 3, 1)),  # au-delà de la fenêtre
    ]
    assert [d.number for d in to_pay(docs, today, 60)] == ["c"]


def test_month_expenses_are_this_month_expenses_with_credits():
    today = date(2026, 12, 11)
    docs = [
        doc("e", date(2026, 12, 1), -10.33, "engie"),
        doc("f", date(2026, 12, 2), 49.99),
        doc("n", date(2026, 11, 30), 20.0),  # mois précédent
        doc("r", date(2026, 12, 3), 800.0, "afedim", Flow.income),  # revenu
        doc("x", date(2026, 12, 4), None),  # montant inconnu
    ]
    assert [d.number for d in month_expenses(docs, today)] == ["e", "f"]


def test_month_table_crosses_months_and_providers_and_forecasts_this_month():
    today = date(2026, 12, 11)
    docs = [
        doc("f11", date(2026, 11, 2), 49.99),
        doc("f12", date(2026, 12, 2), 49.99),
        doc("c11", date(2026, 11, 8), 548.10, "citya"),
        doc("e12", date(2026, 12, 1), -10.33, "engie"),
        doc("e12b", date(2026, 12, 3), 4.0, "engie"),  # deux documents le même mois
        doc("a11", date(2026, 11, 19), 283.19, "afedim", Flow.income),
        doc("o10", date(2026, 10, 1), 19.43, "ovh"),
        doc("b11", date(2026, 11, 9), 20.98, "bouygues"),
    ]
    expected = [
        Expected("citya", date(2026, 12, 20), 548.10),  # attendue ce mois-ci, pas arrivée
        Expected("free", date(2027, 1, 2), 49.99),  # le mois prochain : pas dans la prévision
        Expected("ovh", date(2026, 12, 1), 19.43),
        Expected("afedim", date(2026, 12, 19), 283.19),  # locatif : pas une dépense prévue
        Expected("bouygues", date(2027, 1, 9), 20.98),  # pas facturé ce mois, mais attendu en janvier
        Expected("engie", date(2026, 12, 15), 10.0),  # déjà un document ce mois-ci : rien de plus
    ]
    providers, rows = month_table(docs, expected, today, 3)
    # Par total décroissant, prévisions comprises : OVH (19,43 + 19,43 prévus) passe devant Bouygues.
    assert providers == ["Citya", "Free", "Ovh", "Bouygues", "Engie"]
    dec, nov, octo = rows
    assert (dec.label, nov.label, octo.label) == ("déc. 2026", "nov. 2026", "oct. 2026")
    assert [d.number for d in dec.cells["Engie"]] == ["e12", "e12b"]
    assert dec.expected == {"Citya": 548.10, "Ovh": 19.43}
    assert (dec.expenses, dec.forecast) == (43.66, 611.19)
    assert (nov.expenses, nov.rental, nov.expected) == (619.07, 283.19, {})
    assert "Afedim" not in providers


def test_notify_choices_and_targets():
    from custom_components.openpaperless.notifications import ALL_PHONES, HOME_ASSISTANT, choices, phones, targets

    known = phones(["persistent_notification", "mobile_app_pixel_8", "mobile_app_tablette_salon", "notify"])
    assert known == {"Pixel 8": "mobile_app_pixel_8", "Tablette salon": "mobile_app_tablette_salon"}
    assert choices(known) == [HOME_ASSISTANT, "Pixel 8", "Tablette salon", ALL_PHONES]
    assert choices({"Pixel 8": "mobile_app_pixel_8"}) == [HOME_ASSISTANT, "Pixel 8"]  # « tous » inutile pour un seul
    assert targets("Pixel 8", known) == ["mobile_app_pixel_8"]
    assert sorted(targets(ALL_PHONES, known)) == ["mobile_app_pixel_8", "mobile_app_tablette_salon"]
    assert targets(HOME_ASSISTANT, known) == [] and targets("Ancien tel", known) == []  # disparu : la cloche


def test_card_views_are_the_ones_the_card_knows():
    """View (Python) et VIEW (TypeScript) : une valeur qui traverse la frontière existe des deux côtés."""
    import re
    from pathlib import Path

    from custom_components.openpaperless.dashboard import View

    source = (Path(__file__).parents[1] / "frontend/src/card.ts").read_text()
    block = source[source.index("export const VIEW = {") : source.index("} as const;")]
    assert set(re.findall(r'^\s+\w+: "(\w+)",', block, re.MULTILINE)) == {v.value for v in View}


def test_rental_line_only_with_rental():
    entities = {("factures", "month_total"): "sensor.m", ("factures", "income_month"): "sensor.l"}
    shown = lambda config: [x["entity"] for x in config["views"][0]["cards"][0]["entities"]]
    assert shown(build_config(entities, [])) == ["sensor.m"]
    assert shown(build_config(entities, [], rental=True)) == ["sensor.m", "sensor.l"]


def test_statistics_are_namespaced_by_entry():
    from custom_components.openpaperless.history import statistic_id

    assert statistic_id("01ABC", "eau-idf") == "openpaperless:depenses_01abc_eau_idf"
    assert statistic_id("01ABC", None) != statistic_id("01XYZ", None)  # deux services, deux historiques


def test_an_invoice_that_arrived_without_amount_is_no_longer_expected():
    today = date(2026, 12, 11)
    arrived = doc("F12", date(2026, 12, 2), None)
    exp = [Expected("free", date(2026, 12, 2), 20.0)]
    _, rows = month_table([arrived], exp, today)
    assert rows[0].expected == {}
