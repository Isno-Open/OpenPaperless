"""Ouvrir le PDF d'une facture depuis Home Assistant, chez soi comme en déplacement.

Le PDF vient du service OpenPaperless, qui ne relaie que les documents qu'il a lui-même
déposés. La vue exige l'authentification de Home Assistant ; le tableau de bord y mène par
des liens signés, valables quelques jours et renouvelés à chaque relevé.
"""

from __future__ import annotations

import time
from datetime import timedelta

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant

from .api import OpenPaperlessError
from .const import DOMAIN

PDF_PATH = "/api/openpaperless/{entry_id}/document/{document_id}"
LINK_LIFETIME = timedelta(days=7)


LINK_RENEWAL = timedelta(days=1)
"""Un lien signé est gardé un jour : re-signé à chaque relevé, il changerait l'état toutes les
deux minutes, et chaque changement remplit le journal d'événements."""
_LINKS: dict[tuple[str, int], tuple[str, float]] = {}


def pdf_link(hass: HomeAssistant, entry_id: str, document_id: int | None) -> str | None:
    if document_id is None:
        return None
    key, now = (entry_id, document_id), time.time()
    cached = _LINKS.get(key)
    if cached and now - cached[1] < LINK_RENEWAL.total_seconds():
        return cached[0]
    path = PDF_PATH.format(entry_id=entry_id, document_id=document_id)
    link = async_sign_path(hass, path, LINK_LIFETIME, use_content_user=True)
    _LINKS[key] = (link, now)
    return link


class DocumentView(HomeAssistantView):
    url = PDF_PATH
    name = f"api:{DOMAIN}:document"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str, document_id: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data") or not document_id.isdigit():
            return web.Response(status=404)
        try:
            pdf = await entry.runtime_data.api.pdf(int(document_id))
        except OpenPaperlessError:
            return web.Response(status=404)
        return web.Response(
            body=pdf,
            content_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="facture-{document_id}.pdf"'},
        )
