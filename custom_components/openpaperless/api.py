"""Client de l'API du service OpenPaperless (le même que celui de la page Connecteurs)."""

from __future__ import annotations

from datetime import date
from typing import Any

import aiohttp


class OpenPaperlessError(Exception):
    """Le service ne répond pas, ou répond une erreur."""


class AuthError(OpenPaperlessError):
    """Jeton refusé."""


class OpenPaperlessApi:
    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _request(self, method: str, path: str, **kwargs: Any) -> aiohttp.ClientResponse:
        try:
            r = await self._session.request(
                method, self._url + path, headers=self._headers, timeout=aiohttp.ClientTimeout(total=30), **kwargs
            )
        except (aiohttp.ClientError, TimeoutError) as e:
            raise OpenPaperlessError(f"{method} {path} : {e}") from e
        if r.status == 401:
            raise AuthError("jeton refusé par OpenPaperless")
        if r.status >= 400:
            raise OpenPaperlessError(f"{method} {path} : HTTP {r.status} {await r.text()}")
        return r

    async def connectors(self) -> list[dict[str, Any]]:
        return await (await self._request("GET", "/api/connectors")).json()

    async def summary(self, today: date) -> dict[str, Any]:
        """Les chiffres du jour de Home Assistant, pas de celui du service (fuseaux différents)."""
        return await (await self._request("GET", "/api/summary", params={"today": today.isoformat()})).json()

    async def run(self, connector_id: str) -> None:
        await self._request("POST", f"/api/connectors/{connector_id}/run")

    async def send_code(self, connector_id: str, code: str) -> None:
        await self._request("POST", f"/api/connectors/{connector_id}/code", json={"code": code})

    async def pdf(self, document_id: int) -> bytes:
        return await (await self._request("GET", f"/api/documents/{document_id}/pdf")).read()
