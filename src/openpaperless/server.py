"""Le service : passages automatiques et API de la page Connecteurs.

L'API est appelée par la page Connecteurs du fork de Paperless-ngx, jamais par un
navigateur directement : elle exige le jeton OPENPAPERLESS_API_TOKEN, que seul le serveur
de Paperless connaît.

    GET  /api/connectors                       liste, état, demande de code en cours
    PUT  /api/connectors/{id}/credentials      {"login": "...", "password": "..."}
    PUT  /api/connectors/{id}/enabled          {"enabled": true}
    PUT  /api/connectors/{id}/classification   {"tags": [3], "storage_path": 2, "owner": 1, ...}
    POST /api/connectors/{id}/run              lance un passage (rend 202 tout de suite)
    POST /api/connectors/{id}/code             {"code": "123456"}
"""

from __future__ import annotations

import asyncio
import hmac
import logging
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from aiohttp import web
from playwright.async_api import async_playwright

from .codes import CodeBroker
from .connector import Classification, Connector
from .connectors import CONNECTORS
from .homeassistant import Status, state_payload
from .ledger import document_json, summary
from .planning import expected, expected_amount, is_daytime, local_zone, next_check
from .planning import today as local_today
from .runner import Publisher, Uploader, ledger_records, run_connector, safe_publish_summary, screenshots_dir
from .state import State
from .vault import Vault

SCHEDULE_TICK = timedelta(minutes=15)
"""Fréquence à laquelle le service regarde si un passage est dû ; aucun site n'est contacté."""

log = logging.getLogger("openpaperless")


class Service:
    def __init__(
        self,
        data_dir: Path,
        state: State,
        vault: Vault,
        uploader: Uploader | None,
        publisher: Publisher | None,
        default_enabled: set[str],
        runner: Callable | None = None,
        screenshots: str | None = None,
        paperless_public_url: str | None = None,
    ) -> None:
        self.paperless_public_url = paperless_public_url
        self.data_dir = data_dir
        self.screenshots = screenshots
        self.state = state
        self.vault = vault
        self.uploader = uploader
        self.publisher = publisher
        self.default_enabled = default_enabled
        self.broker = CodeBroker(on_change=self._code_changed)
        self.running: set[str] = set()
        self._tasks: set[asyncio.Task] = set()
        self._runner = runner or self._run_with_browser

    def _code_changed(self, connector_id: str, prompt: str | None) -> None:
        if self.publisher and prompt:
            cls = CONNECTORS[connector_id]
            total = self.state.last_twelve_months_total(connector_id)
            self.publisher.publish(cls, state_payload(Status.code_needed, None, total))

    def describe(self, cls: type[Connector]) -> dict:
        return {
            "id": cls.id,
            "name": cls.name,
            "portal": cls.portal,
            "category": cls.category.value,
            "credentials": list(cls.credentials),
            "configured": self.vault.configured(cls.id, cls.credentials),
            "enabled": self.vault.enabled(cls.id, cls.id in self.default_enabled),
            "running": cls.id in self.running,
            "code_prompt": self.broker.pending(cls.id),
            "code_request": self.broker.pending_id(cls.id),
            "invoices": self.state.count(cls.id),
            "last_run": self.state.last_run(cls.id),
            # Seuls les connecteurs activés et configurés passent : pour les autres, aucun passage prévu.
            "next_check": self.next_check(cls.id).isoformat() if cls.id in self.enabled_ids() else None,
            "expected": self.expected(cls.id),
            "document_type": cls.document_type,
            "classification": self.vault.classification(cls.id).to_dict(),
        }

    def start(self, connector_id: str) -> bool:
        """Lance un passage en tâche de fond. Rend False s'il en tourne déjà un."""
        if connector_id in self.running:
            return False
        self.running.add(connector_id)
        task = asyncio.create_task(self._run(connector_id))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return True

    async def _run(self, connector_id: str) -> None:
        try:
            await self._runner(connector_id)
        except Exception as e:  # noqa: BLE001 : navigateur qui ne démarre pas, coffre illisible...
            # Hors du passage lui-même, rien n'était enregistré : le connecteur restait dû, relancé
            # chaque quart d'heure, et la page comme Home Assistant montraient l'état d'avant.
            log.error("%s : le passage n'a pas pu commencer : %s", connector_id, e)
            self.state.record_run(connector_id, ok=False, message=f"{type(e).__name__}: {e}")
        finally:
            self.running.discard(connector_id)
            self.publish_summary()

    def summary(self, today: date | None = None) -> dict:
        """`today` : la date de celui qui demande (Home Assistant a son fuseau), sinon celle du service."""
        records = ledger_records(self.state, CONNECTORS.values())
        out = summary(records, today or local_today(), self.paperless_public_url)
        out["documents"] = [document_json(r, self.paperless_public_url) for r in records]
        return out

    def publish_summary(self) -> None:
        """Le tableau de bord « Factures » de Home Assistant, recalculé depuis l'état."""
        safe_publish_summary(self.publisher, self.state, CONNECTORS.values(), self.paperless_public_url)

    def build(self, connector_id: str) -> Connector:
        """Le connecteur avec ses identifiants, sa demande d'action et la garde de ses secrets."""
        cls = CONNECTORS[connector_id]

        async def ask(prompt: str) -> str:
            return await self.broker.request(connector_id, prompt)

        def save(key: str, value: str) -> None:
            self.vault.set_credentials(connector_id, {key: value})

        connector = cls(
            self.vault.credentials(connector_id, cls.credentials + cls.obtained),
            screenshots_dir(self.screenshots, connector_id),
            ask_code=ask,
            save_secret=save,
        )
        connector.classification = self.vault.classification(connector_id)
        return connector

    async def _run_with_browser(self, connector_id: str) -> None:
        connector = self.build(connector_id)
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                await run_connector(
                    browser,
                    connector,
                    self.state,
                    self.uploader,
                    self.publisher,
                    session=self.session_path(connector_id),
                )
            finally:
                await browser.close()

    def session_path(self, connector_id: str) -> Path:
        return self.data_dir / "sessions" / f"{connector_id}.json"

    def forget_session(self, connector_id: str) -> None:
        self.session_path(connector_id).unlink(missing_ok=True)

    def enabled_ids(self) -> list[str]:
        return [
            c.id
            for c in CONNECTORS.values()
            if self.vault.enabled(c.id, c.id in self.default_enabled) and self.vault.configured(c.id, c.credentials)
        ]

    def next_check(self, connector_id: str, now: datetime | None = None) -> datetime:
        """Le prochain passage prévu, autour de la date attendue de la prochaine facture."""
        run = self.state.last_run(connector_id)
        issued = [d[1] for d in self.state.documents(connector_id)]
        last = None if run is None else datetime.fromisoformat(run["at"])
        return next_check(issued, last, bool(run and run["ok"]), now or datetime.now(UTC), local_zone())

    def expected(self, connector_id: str) -> dict | None:
        """La prochaine facture attendue : date et montant habituel, pour prévoir le mois."""
        docs = self.state.documents(connector_id)
        day = expected([d[1] for d in docs])
        if day is None:
            return None
        amount = expected_amount([(d[1], d[3]) for d in docs])
        return {"date": day.isoformat(), "amount": None if amount is None else float(amount)}

    def due_ids(self, now: datetime) -> list[str]:
        """Les connecteurs activés dont le passage est dû. La nuit, aucun : un passage en retard
        (service redémarré, premier passage) attend le matin, car il peut demander un code.
        « Récupérer », lancé par l'utilisateur, ne passe pas par ici."""
        if not is_daytime(now, local_zone()):
            return []
        return [cid for cid in self.enabled_ids() if self.next_check(cid, now) <= now]

    async def schedule(self) -> None:
        """Passe chez chaque connecteur activé quand son passage est dû ; un connecteur à la fois."""
        while True:
            await self.tick(datetime.now(UTC))
            await asyncio.sleep(SCHEDULE_TICK.total_seconds())

    async def tick(self, now: datetime) -> None:
        """Un tour : les passages dus, l'un après l'autre, puis le résumé republié.

        Le résumé dépend aussi de la date (mois en cours, échéances passées) : sans passage dû
        pendant des semaines, Home Assistant par MQTT garderait le mois précédent.
        """
        for cid in self.due_ids(now):
            if self.start(cid):
                while cid in self.running:
                    await asyncio.sleep(1)
        self.publish_summary()


def build_app(service: Service, token: str) -> web.Application:
    @web.middleware
    async def auth(request: web.Request, handler):
        given = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if not token or not hmac.compare_digest(given, token):
            raise web.HTTPUnauthorized(text="jeton invalide")
        return await handler(request)

    def connector_or_404(request: web.Request) -> type[Connector]:
        cls = CONNECTORS.get(request.match_info["id"])
        if cls is None:
            raise web.HTTPNotFound(text="connecteur inconnu")
        return cls

    async def list_connectors(request: web.Request) -> web.Response:
        return web.json_response([service.describe(c) for c in CONNECTORS.values()])

    async def get_summary(request: web.Request) -> web.Response:
        """Le registre pour l'intégration Home Assistant : chiffres du jour, et TOUS les documents
        (l'intégration en tire l'historique mensuel, le calendrier et les nouvelles factures).
        `?today=AAAA-MM-JJ` : la date locale de Home Assistant, pour que le mois et les échéances
        soient ceux de son tableau de bord."""
        raw = request.query.get("today")
        try:
            today = date.fromisoformat(raw) if raw else None
        except ValueError:
            raise web.HTTPBadRequest(text="today : date AAAA-MM-JJ attendue") from None
        return web.json_response(service.summary(today))

    async def get_pdf(request: web.Request) -> web.Response:
        """Le PDF d'un document DÉPOSÉ PAR CE SERVICE, pour l'ouvrir depuis Home Assistant.

        Le jeton de Paperless reste ici ; tout autre document de Paperless est refusé (404), le
        relais ne doit pas ouvrir toute la bibliothèque à qui détient le jeton du service.
        """
        try:
            document_id = int(request.match_info["document_id"])
        except ValueError as e:
            raise web.HTTPNotFound(text="document inconnu") from e
        if service.uploader is None or not service.state.deposited(document_id):
            raise web.HTTPNotFound(text="document inconnu")
        pdf = await service.uploader.download(document_id)
        return web.Response(
            body=pdf,
            content_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="facture-{document_id}.pdf"'},
        )

    async def put_credentials(request: web.Request) -> web.Response:
        cls = connector_or_404(request)
        body = await request.json()
        if not isinstance(body, dict):
            raise web.HTTPBadRequest(text="un objet JSON est attendu")
        unknown = set(body) - set(cls.credentials)
        if unknown:
            raise web.HTTPBadRequest(text=f"clés inconnues : {sorted(unknown)}")
        if not all(isinstance(v, str) for v in body.values()):
            raise web.HTTPBadRequest(text="chaque identifiant doit être une chaîne")
        service.vault.set_credentials(cls.id, body)
        if any(body.values()):
            service.forget_session(cls.id)  # d'autres identifiants : la session de l'ancien compte ne vaut plus
        return web.json_response(service.describe(cls))

    async def put_enabled(request: web.Request) -> web.Response:
        cls = connector_or_404(request)
        body = await request.json()
        if not isinstance(body.get("enabled"), bool):
            raise web.HTTPBadRequest(text="enabled doit valoir true ou false")
        service.vault.set_enabled(cls.id, body["enabled"])
        return web.json_response(service.describe(cls))

    async def put_classification(request: web.Request) -> web.Response:
        cls = connector_or_404(request)
        try:
            c = Classification.from_dict(await request.json())
        except ValueError as e:
            raise web.HTTPBadRequest(text=str(e)) from e
        service.vault.set_classification(cls.id, c)
        return web.json_response(service.describe(cls))

    async def post_run(request: web.Request) -> web.Response:
        cls = connector_or_404(request)
        if not service.vault.configured(cls.id, cls.credentials):
            raise web.HTTPConflict(text="identifiants manquants")
        if not service.start(cls.id):
            raise web.HTTPConflict(text="un passage est déjà en cours")
        return web.json_response(service.describe(cls), status=202)

    async def post_code(request: web.Request) -> web.Response:
        cls = connector_or_404(request)
        body = await request.json()
        code = str(body.get("code", "")).strip()
        if not code:
            raise web.HTTPBadRequest(text="code vide")
        if not service.broker.submit(cls.id, code):
            raise web.HTTPConflict(text="aucun code attendu pour ce connecteur")
        return web.json_response({"accepted": True})

    app = web.Application(middlewares=[auth])
    app.router.add_get("/api/connectors", list_connectors)
    app.router.add_get("/api/summary", get_summary)
    app.router.add_get("/api/documents/{document_id}/pdf", get_pdf)
    app.router.add_put("/api/connectors/{id}/credentials", put_credentials)
    app.router.add_put("/api/connectors/{id}/enabled", put_enabled)
    app.router.add_put("/api/connectors/{id}/classification", put_classification)
    app.router.add_post("/api/connectors/{id}/run", post_run)
    app.router.add_post("/api/connectors/{id}/code", post_code)
    return app
