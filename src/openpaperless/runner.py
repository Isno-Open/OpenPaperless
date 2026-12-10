"""Un passage : pour chaque connecteur activé, récupérer les nouvelles factures et les déposer."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from playwright.async_api import Browser

from .connector import Connector, Invoice
from .homeassistant import Status, state_payload
from .paperless import Uploaded
from .state import State

log = logging.getLogger("openpaperless")


class Uploader(Protocol):
    async def upload(self, connector: Connector, invoice: Invoice, pdf: bytes) -> Uploaded: ...


class Publisher(Protocol):
    def announce(self, connector: type[Connector]) -> None: ...
    def publish(self, connector: type[Connector], payload: str) -> None: ...


@dataclass
class Report:
    connector: str
    found: int = 0
    uploaded: int = 0
    duplicates: int = 0
    error: str | None = None
    invoices: list[Invoice] = field(default_factory=list)


async def run_connector(
    browser: Browser,
    connector: Connector,
    state: State,
    uploader: Uploader | None,
    publisher: Publisher | None,
    limit: int | None = None,
    session: Path | None = None,
) -> Report:
    """Un connecteur, de la connexion au dépôt. `uploader=None` = simple inventaire."""
    report = Report(connector.id)
    if publisher:
        publisher.announce(type(connector))
    # La session du navigateur (cookies, « se souvenir de cet appareil ») est gardée d'un
    # passage à l'autre : sans elle, un site à code de sécurité en redemanderait un chaque jour.
    stored = str(session) if session and session.exists() else None
    context = await browser.new_context(locale="fr-FR", viewport={"width": 1280, "height": 900}, storage_state=stored)
    try:
        page = await context.new_page()
        await connector.login(page)
        if session:
            await save_session(context, session)
        invoices = await connector.list_invoices(page)
        report.found, report.invoices = len(invoices), invoices
        known = state.known(connector.id)
        # Les plus anciennes d'abord : Paperless les reçoit dans l'ordre chronologique.
        todo = [i for i in reversed(invoices) if i.number not in known]
        if limit is not None:
            todo = todo[:limit]
        for invoice in todo if uploader else []:
            pdf = await connector.download(page, invoice)
            invoice = connector.enrich(invoice, pdf)
            up = await uploader.upload(connector, invoice, pdf)
            state.remember(connector.id, invoice, up.document_id)
            report.duplicates += up.duplicate
            report.uploaded += not up.duplicate
            log.info("%s : %s déposée%s", connector.id, invoice.number, " (déjà présente)" if up.duplicate else "")
        state.record_run(connector.id, ok=True)
        if publisher:
            last = invoices[0] if invoices else None
            publisher.publish(
                type(connector), state_payload(Status.ok, last, state.last_twelve_months_total(connector.id))
            )
    except Exception as e:  # noqa: BLE001 : un connecteur cassé ne doit pas arrêter les autres
        report.error = f"{type(e).__name__}: {e}"
        log.error("%s : %s", connector.id, report.error)
        state.record_run(connector.id, ok=False, message=report.error)
        if publisher:
            publisher.publish(
                type(connector), state_payload(Status.error, None, state.last_twelve_months_total(connector.id))
            )
    finally:
        await context.close()
    return report


async def save_session(context, path: Path) -> None:
    """Écrit l'état du navigateur, lisible du seul propriétaire : il vaut un mot de passe."""
    path.parent.mkdir(parents=True, exist_ok=True)
    await context.storage_state(path=str(path))
    path.chmod(0o600)


def screenshots_dir(base: str | None, connector_id: str) -> Path | None:
    return Path(base) / connector_id if base else None
