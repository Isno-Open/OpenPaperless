"""Un passage : pour chaque connecteur activé, récupérer les nouvelles factures et les déposer."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, replace
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from playwright.async_api import Browser

from .connector import Connector, Invoice
from .homeassistant import Status, state_payload
from .ledger import Record, summary
from .paperless import DocumentGone, StillProcessing, Uploaded
from .planning import today as local_today
from .state import State, twelve_months_total

log = logging.getLogger("openpaperless")


class Uploader(Protocol):
    async def upload(self, connector: Connector, invoice: Invoice, pdf: bytes) -> Uploaded: ...
    async def set_permissions(self, document_id: int, connector: Connector) -> None: ...
    async def download(self, document_id: int) -> bytes: ...
    async def correct(self, document_id: int, connector: Connector, invoice: Invoice) -> None: ...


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
    safe_announce(publisher, connector)
    context = await open_context(browser, session)
    enriched: dict[str, Invoice] = {}
    try:
        page = await context.new_page()
        await connector.login(page)
        if session:
            await save_session(context, session)
        invoices = await connector.list_invoices(page)
        report.found, report.invoices = len(invoices), invoices
        known = state.known(connector.id)
        if not known:
            state.set_reading(connector.id, connector.reading)  # rien à relire : tout sera lu ainsi
        # Les plus anciennes d'abord : Paperless les reçoit dans l'ordre chronologique.
        todo = [i for i in reversed(invoices) if i.number not in known]
        if limit is not None:
            todo = todo[:limit]
        for invoice in todo if uploader else []:
            pdf = await connector.download(page, invoice)
            invoice = connector.enrich(invoice, pdf)
            enriched[invoice.number] = invoice
            retry = state.permissions_pending(connector.id, invoice.number)
            # Un PDF déjà remis par ce service (analyse trop longue) : son « doublon » est le nôtre.
            # Un échec AVANT la remise ne prouve rien : le document existant peut venir d'ailleurs.
            ours = state.attempted(connector.id, invoice.number)
            try:
                up = await uploader.upload(connector, invoice, pdf)
            except StillProcessing:
                state.mark_attempt(connector.id, invoice.number)
                raise
            # Droits posés sur un document que ce service vient de créer, qu'il avait créé sans
            # réussir à les poser, ou qu'il avait remis à Paperless sans en voir la fin. Jamais sur un doublon venu d'ailleurs (import à la main,
            # autre collecteur) : ce serait changer son propriétaire et retirer ses partages.
            if (
                up.document_id is not None
                and connector.classification.has_permissions
                and (not up.duplicate or retry or ours)
            ):
                state.mark_permissions_pending(connector.id, invoice.number)
                await uploader.set_permissions(up.document_id, connector)
            state.remember(connector.id, invoice, up.document_id, foreign=up.duplicate and not (retry or ours))
            report.duplicates += up.duplicate
            report.uploaded += not up.duplicate
            log.info("%s : %s déposée%s", connector.id, invoice.number, " (déjà présente)" if up.duplicate else "")
        if uploader:
            await correct_credits(connector, state, uploader, invoices)
            await reread(connector, state, uploader)
        state.record_run(connector.id, ok=True)
        current = [enriched.get(i.number) or state.completed(connector.id, i) for i in invoices]
        last = current[0] if current else None
        safe_publish(publisher, connector, state_payload(Status.ok, last, total(state, connector.id, current)))
    except Exception as e:  # noqa: BLE001 : un connecteur cassé ne doit pas arrêter les autres
        report.error = f"{type(e).__name__}: {e}"
        log.error("%s : %s", connector.id, report.error)
        state.record_run(connector.id, ok=False, message=report.error)
        safe_publish(publisher, connector, state_payload(Status.error, None, total(state, connector.id, [])))
    finally:
        await context.close()
    return report


async def correct_credits(connector: Connector, state: State, uploader: Uploader, invoices: list[Invoice]) -> None:
    """Un document déjà déposé comme dû, que le site donne maintenant en faveur du client.

    Cas réel (Engie, 2026-12-11) : la facture annuelle d'un remboursement avait été déposée
    avec un montant positif. Le service corrige lui-même sa base et Paperless ; Home
    Assistant suit au relevé suivant. Seul un changement de signe vers l'avoir est repris :
    pour le reste, le montant lu dans le PDF au dépôt fait foi.
    """
    stored = state.amounts(connector.id)
    for invoice in invoices:
        before = stored.get(invoice.number)
        if invoice.amount is None or invoice.amount >= 0 or before is None or before[1] <= 0:
            continue
        doc = state.own_document_id(connector.id, invoice.number)
        try:
            if doc is not None:
                await uploader.correct(
                    doc, connector, replace(state.completed(connector.id, invoice), amount=invoice.amount)
                )
        except DocumentGone:
            log.info("%s : %s supprimée de Paperless, plus rien à corriger", connector.id, invoice.number)
        except Exception as e:  # noqa: BLE001 : un document verrouillé ne bloque pas le passage
            log.warning(
                "%s : %s non corrigée en avoir, reprise au passage suivant : %s", connector.id, invoice.number, e
            )
            continue
        state.correct_amount(connector.id, invoice.number, invoice.amount)
        log.info("%s : %s corrigée en avoir (%s)", connector.id, invoice.number, invoice.amount)


async def reread(connector: Connector, state: State, uploader: Uploader) -> None:
    """Relit les PDF déjà déposés quand la lecture du connecteur a changé, et corrige.

    Les documents sont relus depuis Paperless, pas retéléchargés du site. Un document
    supprimé de Paperless n'a plus rien à corriger. Un document en échec (droits retirés,
    PDF illisible, Paperless indisponible) est passé sans faire échouer le passage ni
    bloquer les nouvelles factures ; la version n'avance qu'une fois tout relu, et le
    passage suivant relit (une correction déjà faite ne se refait pas : le montant concorde).
    """
    if state.reading(connector.id) >= connector.reading:
        return
    failed = 0
    for number, issued, due, amount, doc in state.documents(connector.id):
        if doc is None or state.foreign(connector.id, number):
            continue
        try:
            read = connector.enrich(Invoice(number, issued, "", amount, due), await uploader.download(doc))
            if read.amount is not None and read.amount != amount:
                await uploader.correct(doc, connector, read)
                state.correct_amount(connector.id, number, read.amount)
                log.info("%s : %s relue, montant %s au lieu de %s", connector.id, number, read.amount, amount)
        except DocumentGone:
            log.info("%s : %s supprimée de Paperless, rien à relire", connector.id, number)
        except Exception as e:  # noqa: BLE001 : voir la docstring
            failed += 1
            log.warning("%s : %s non relue (document %s) : %s", connector.id, number, doc, e)
    if failed:
        log.warning("%s : %d document(s) à relire au passage suivant", connector.id, failed)
        return
    state.set_reading(connector.id, connector.reading)


def total(state: State, connector_id: str, invoices: list[Invoice]) -> Decimal:
    """Total sur 12 mois : les montants déjà déposés, complétés par ceux de l'inventaire.

    Un passage limité (--limit) n'a pas encore tout déposé : l'inventaire du site connaît
    déjà les montants récents, il ne faut pas publier un total qui les ignore.
    """
    known = state.amounts(connector_id)
    for i in invoices:
        # Seulement ce que l'état ignore : sa date vient du PDF, celle du site est souvent le 1er du mois.
        if i.amount is not None and i.number not in known:
            known[i.number] = (i.issued, i.amount)
    return twelve_months_total(known.values(), local_today())


def ledger_records(state: State, classes) -> list[Record]:
    """Tous les documents déposés, de tous les connecteurs connus, pour le tableau de bord."""
    return [
        Record(cls.id, cls.name, cls.flow, number, issued, due, amount, doc)
        for cls in classes
        for number, issued, due, amount, doc in state.documents(cls.id)
    ]


def safe_publish_summary(publisher, state: State, classes, paperless_url: str | None = None) -> None:
    """Publie l'appareil « Factures ». Home Assistant facultatif : une erreur ne coupe rien."""
    if publisher is None or not hasattr(publisher, "publish_summary"):
        return
    try:
        publisher.publish_summary(summary(ledger_records(state, classes), local_today(), paperless_url))
    except Exception as e:  # noqa: BLE001 : idem
        log.warning("publication du tableau de bord vers Home Assistant impossible (%s)", e)


def safe_announce(publisher: Publisher | None, connector: Connector) -> None:
    if publisher:
        try:
            publisher.announce(type(connector))
        except Exception as e:  # noqa: BLE001 : Home Assistant est facultatif, la collecte ne s'arrête pas
            log.warning("%s : annonce à Home Assistant impossible (%s)", connector.id, e)


def safe_publish(publisher: Publisher | None, connector: Connector, payload: str) -> None:
    if publisher:
        try:
            publisher.publish(type(connector), payload)
        except Exception as e:  # noqa: BLE001 : idem
            log.warning("%s : publication vers Home Assistant impossible (%s)", connector.id, e)


# Le navigateur sans écran s'annonce « HeadlessChrome » : Engie (CloudFront) répond alors 403
# avant même la connexion (constaté le 2026-12-10). On s'annonce comme un Chrome ordinaire.
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"


async def open_context(browser: Browser, session: Path | None):
    """Contexte du navigateur avec la session gardée ; une session illisible est jetée."""
    options = {"locale": "fr-FR", "viewport": {"width": 1280, "height": 900}, "user_agent": USER_AGENT}
    if session and session.exists():
        try:
            return await browser.new_context(storage_state=str(session), **options)
        except Exception as e:  # noqa: BLE001 : fichier tronqué ou corrompu
            log.warning("session illisible (%s), on repart sans : %s", session.name, e)
            session.unlink(missing_ok=True)
    return await browser.new_context(**options)


async def save_session(context, path: Path) -> None:
    """Écrit l'état du navigateur, lisible du seul propriétaire : il vaut un mot de passe."""
    path.parent.mkdir(parents=True, exist_ok=True)
    await context.storage_state(path=str(path))
    path.chmod(0o600)


def screenshots_dir(base: str | None, connector_id: str) -> Path | None:
    return Path(base) / connector_id if base else None
