"""Dépôt des factures dans Paperless-ngx, par son API officielle.

Au premier passage, le client crée ce qui lui manque (correspondant, type de document,
étiquette de catégorie, champs personnalisés). Il ne modifie jamais un objet existant :
un utilisateur qui a renommé ou réglé quelque chose garde son réglage.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from enum import StrEnum

import httpx

from .connector import Connector, Invoice


class Field(StrEnum):
    """Champs personnalisés posés sur chaque facture : nom dans Paperless."""

    amount = "Montant"
    due = "Échéance"
    number = "Numéro de facture"


FIELD_TYPES = {Field.amount: "monetary", Field.due: "date", Field.number: "string"}
DOCUMENT_TYPE = "Facture"
CURRENCY = "EUR"
TASK_POLL_SECONDS = 2
TASK_TIMEOUT_SECONDS = 600


class TaskStatus(StrEnum):
    success = "SUCCESS"
    failure = "FAILURE"


@dataclass(frozen=True)
class Uploaded:
    document_id: int | None
    duplicate: bool


class Paperless:
    def __init__(self, url: str, token: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.http = httpx.AsyncClient(
            base_url=url.rstrip("/"),
            headers={"Authorization": f"Token {token}", "Accept": "application/json; version=9"},
            timeout=60,
            transport=transport,
        )
        self._ids: dict[tuple[str, str], int] = {}

    async def close(self) -> None:
        await self.http.aclose()

    async def _ensure(self, kind: str, name: str, extra: dict | None = None) -> int:
        """Id de l'objet `name` dans /api/<kind>/, créé s'il n'existe pas."""
        key = (kind, name)
        if key in self._ids:
            return self._ids[key]
        r = await self.http.get(f"/api/{kind}/", params={"name__iexact": name})
        r.raise_for_status()
        found = r.json()["results"]
        if found:
            obj_id = found[0]["id"]
        else:
            r = await self.http.post(f"/api/{kind}/", json={"name": name, **(extra or {})})
            r.raise_for_status()
            obj_id = r.json()["id"]
        self._ids[key] = obj_id
        return obj_id

    async def upload(self, connector: Connector, invoice: Invoice, pdf: bytes) -> Uploaded:
        correspondent = await self._ensure("correspondents", connector.name)
        doc_type = await self._ensure("document_types", DOCUMENT_TYPE)
        tag = await self._ensure("tags", connector.category.value)
        fields: dict[str, str] = {
            str(
                await self._ensure("custom_fields", Field.number, {"data_type": FIELD_TYPES[Field.number]})
            ): invoice.number
        }
        if invoice.amount is not None:
            fid = await self._ensure("custom_fields", Field.amount, {"data_type": FIELD_TYPES[Field.amount]})
            fields[str(fid)] = f"{CURRENCY}{invoice.amount:.2f}"
        if invoice.due is not None:
            fid = await self._ensure("custom_fields", Field.due, {"data_type": FIELD_TYPES[Field.due]})
            fields[str(fid)] = invoice.due.isoformat()

        r = await self.http.post(
            "/api/documents/post_document/",
            files={"document": (f"{connector.id}-{invoice.number}.pdf", pdf, "application/pdf")},
            data={
                "title": f"{connector.name} {invoice.issued:%Y-%m} n° {invoice.number}",
                "created": invoice.issued.isoformat(),
                "correspondent": str(correspondent),
                "document_type": str(doc_type),
                "tags": str(tag),
                "custom_fields": json.dumps(fields),
            },
        )
        r.raise_for_status()
        return await self._wait(r.json())

    async def _wait(self, task_id: str) -> Uploaded:
        """Attend la fin de l'analyse du document. Un doublon n'est pas une erreur."""
        for _ in range(TASK_TIMEOUT_SECONDS // TASK_POLL_SECONDS):
            r = await self.http.get("/api/tasks/", params={"task_id": task_id})
            r.raise_for_status()
            tasks = r.json()
            task = tasks[0] if tasks else {}
            status = task.get("status")
            if status == TaskStatus.success:
                return Uploaded(
                    document_id=task.get("related_document") and int(task["related_document"]), duplicate=False
                )
            if status == TaskStatus.failure:
                if "duplicate" in (task.get("result") or "").lower():
                    return Uploaded(document_id=None, duplicate=True)
                raise RuntimeError(f"Paperless a refusé le document : {task.get('result')}")
            await asyncio.sleep(TASK_POLL_SECONDS)
        raise TimeoutError(f"Paperless n'a pas fini d'analyser le document (tâche {task_id})")
