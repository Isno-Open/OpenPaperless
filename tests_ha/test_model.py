"""Calculs purs de l'intégration."""

from datetime import date

from custom_components.openpaperless.const import ConnectorStatus, Flow
from custom_components.openpaperless.dashboard import build_config
from custom_components.openpaperless.model import Document, connector_status, monthly_sums, new_documents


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
    assert new_documents(docs, None) == []
    assert [d.number for d in new_documents(docs, {"free:a"})] == ["b"]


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
    config = build_config(entities, [("free", "Free"), ("eau-idf", "Eau")], [])
    cards = config["views"][1]["cards"]
    assert [c["title"] for c in cards] == ["Free", "Eau"]
    assert [len(c["entities"]) for c in cards] == [len(keys), len(keys)]
    assert {c["type"] for c in cards} == {"entities"}
