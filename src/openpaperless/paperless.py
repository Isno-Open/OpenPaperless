"""Dépôt des factures dans Paperless-ngx, par son API officielle.

Au premier passage, le client crée ce qui lui manque (correspondant, type de document,
étiquette de catégorie, champs personnalisés). Il ne modifie jamais un objet existant :
un utilisateur qui a renommé ou réglé quelque chose garde son réglage.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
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
CURRENCY = "EUR"
DUPLICATE_ID = re.compile(r"#(\d+)\)?\s*$")
TASK_POLL_SECONDS = 2
TASK_TIMEOUT_SECONDS = 600


class TaskStatus(StrEnum):
    success = "SUCCESS"
    failure = "FAILURE"


class StillProcessing(TimeoutError):
    """Le PDF a été remis à Paperless, qui ne l'a pas fini dans le délai : il le créera
    sans doute quand même. Ce document-là est le nôtre, même vu plus tard en doublon."""


class DocumentGone(Exception):
    """Le document n'existe plus dans Paperless (supprimé par l'utilisateur) : rien à corriger."""


def _check(r: httpx.Response, document_id: int) -> None:
    if r.status_code == httpx.codes.NOT_FOUND:
        raise DocumentGone(document_id)
    r.raise_for_status()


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

    async def existing(self, pdf: bytes) -> int | None:
        """L'id d'un document que Paperless a déjà pour ce fichier, ou None.

        Paperless-ngx v3 ne refuse plus un doublon : il en crée un second. On le lui demande
        donc avant d'envoyer, par l'empreinte du fichier d'origine (SHA-256 en v3, MD5 pour
        les documents venus de la v2). Cas réels : un dépôt dont l'analyse a dépassé le délai,
        une facture déjà importée à la main.
        """
        for checksum in (hashlib.sha256(pdf).hexdigest(), hashlib.md5(pdf).hexdigest()):
            r = await self.http.get("/api/documents/", params={"checksum__iexact": checksum, "fields": "id"})
            r.raise_for_status()
            if found := r.json().get("results"):
                return int(found[0]["id"])
        return None

    async def upload(self, connector: Connector, invoice: Invoice, pdf: bytes) -> Uploaded:
        if (known := await self.existing(pdf)) is not None:
            return Uploaded(document_id=known, duplicate=True)
        c = connector.classification
        correspondent = c.correspondent or await self._ensure("correspondents", connector.name)
        doc_type = c.document_type or await self._ensure(
            "document_types", invoice.document_type or connector.document_type
        )
        tags = list(c.tags) if c.tags is not None else [await self._ensure("tags", connector.category.value)]
        fields = await self._fields(invoice)

        data: dict[str, str | list[str]] = {
            "title": f"{connector.name} {invoice.issued:%Y-%m} n° {invoice.number}",
            "created": invoice.issued.isoformat(),
            "correspondent": str(correspondent),
            "document_type": str(doc_type),
            "tags": [str(t) for t in tags],
            "custom_fields": json.dumps(fields),
        }
        if c.storage_path is not None:
            data["storage_path"] = str(c.storage_path)
        r = await self.http.post(
            "/api/documents/post_document/",
            files={"document": (f"{connector.id}-{invoice.number}.pdf", pdf, "application/pdf")},
            data=data,
        )
        r.raise_for_status()
        return await self._wait(r.json())

    async def _fields(self, invoice: Invoice) -> dict[str, str]:
        """Champs personnalisés d'une facture : id du champ → valeur."""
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
        return fields

    async def correct(self, document_id: int, connector: Connector, invoice: Invoice) -> None:
        """Montant et type d'un document déjà déposé, quand le site les a donnés autrement.

        Paperless remplace TOUTE la liste des champs personnalisés d'un document modifié : on
        part donc de ceux qu'il porte déjà (posés par l'utilisateur ou un workflow), et seuls les
        nôtres changent. Un type de document choisi dans le classement reste celui de l'utilisateur.
        """
        r = await self.http.get(f"/api/documents/{document_id}/")
        _check(r, document_id)
        current = {str(f["field"]): f["value"] for f in r.json().get("custom_fields", [])}
        merged = current | await self._fields(invoice)
        body: dict = {"custom_fields": [{"field": int(k), "value": v} for k, v in merged.items()]}
        if connector.classification.document_type is None and invoice.document_type:
            body["document_type"] = await self._ensure("document_types", invoice.document_type)
        r = await self.http.patch(f"/api/documents/{document_id}/", json=body)
        _check(r, document_id)

    async def download(self, document_id: int) -> bytes:
        """Le PDF d'origine d'un document, tel que Paperless le garde."""
        r = await self.http.get(f"/api/documents/{document_id}/download/", params={"original": "true"})
        _check(r, document_id)
        return r.content

    async def set_permissions(self, document_id: int, connector: Connector) -> None:
        """Propriétaire et droits choisis pour ce fournisseur : post_document ne les prend pas."""
        c = connector.classification
        body: dict = {
            "set_permissions": {
                "view": {"users": list(c.view_users), "groups": list(c.view_groups)},
                "change": {"users": list(c.change_users), "groups": list(c.change_groups)},
            }
        }
        if c.owner is not None:
            body["owner"] = c.owner
        r = await self.http.patch(f"/api/documents/{document_id}/", json=body)
        r.raise_for_status()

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
                result = task.get("result") or ""
                if "duplicate" in result.lower():
                    # « It is a duplicate of Titre (#123) » : l'id du document déjà présent.
                    m = DUPLICATE_ID.search(result)
                    return Uploaded(document_id=int(m.group(1)) if m else None, duplicate=True)
                raise RuntimeError(f"Paperless a refusé le document : {task.get('result')}")
            await asyncio.sleep(TASK_POLL_SECONDS)
        raise StillProcessing(f"Paperless n'a pas fini d'analyser le document (tâche {task_id})")
