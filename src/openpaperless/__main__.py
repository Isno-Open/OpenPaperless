"""Point d'entrée.

    openpaperless                 service : API de la page Connecteurs + passages automatiques
    openpaperless --once          un passage des connecteurs de OPENPAPERLESS_CONNECTORS, puis sortie
    openpaperless --dry-run       inventaire sans rien déposer

La configuration passe par des variables d'environnement, listées dans le README. En
mode service, les identifiants se saisissent dans la page Connecteurs ; les variables
<ID>_<CLÉ> (FREE_LOGIN...) restent un repli.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from aiohttp import web
from playwright.async_api import async_playwright

from .connector import env_name
from .connectors import CONNECTORS
from .homeassistant import HomeAssistant
from .paperless import Paperless
from .runner import run_connector, safe_publish_summary, screenshots_dir
from .server import Service, build_app
from .state import State
from .vault import Vault, load_key

DEFAULT_INTERVAL_HOURS = 24
DEFAULT_MQTT_PORT = 1883
DEFAULT_API_PORT = 8080


def env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(f"OPENPAPERLESS_{name}", default)


def credentials(connector_id: str, keys: tuple[str, ...]) -> dict[str, str]:
    return {k: os.environ.get(env_name(connector_id, k), "") for k in keys}


async def run_once(args: argparse.Namespace) -> int:
    enabled = [c.strip() for c in (env("CONNECTORS") or "").split(",") if c.strip()]
    unknown = [c for c in enabled if c not in CONNECTORS]
    if not enabled or unknown:
        print(f"OPENPAPERLESS_CONNECTORS doit lister des connecteurs parmi {sorted(CONNECTORS)} (inconnus : {unknown})")
        return 2
    data = Path(env("DATA", "/data"))
    state = State(data / "state.sqlite")
    vault = Vault(data / "vault.sqlite", load_key(data))
    paperless = None
    if not args.dry_run:
        url, token = os.environ.get("PAPERLESS_URL"), os.environ.get("PAPERLESS_TOKEN")
        if not url or not token:
            print("PAPERLESS_URL et PAPERLESS_TOKEN sont obligatoires (sauf avec --dry-run)")
            return 2
        paperless = Paperless(url, token)
    ha = None if args.dry_run else home_assistant()
    failures = 0
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        for cid in enabled:
            cls = CONNECTORS[cid]
            connector = cls(credentials(cid, cls.credentials + cls.obtained), screenshots_dir(env("SCREENSHOTS"), cid))
            # Le classement choisi dans la page vaut aussi pour un passage lancé à la main.
            connector.classification = vault.classification(cid)
            r = await run_connector(browser, connector, state, paperless, ha, args.limit)
            failures += r.error is not None
            print(
                f"{cid} : {r.found} documents en ligne, {r.uploaded} déposés, {r.duplicates} déjà présents"
                + (f", ERREUR {r.error}" if r.error else "")
            )
            if args.dry_run:
                for i in r.invoices:
                    print(f"  {i.issued}  {i.number:>14}  {i.amount if i.amount is not None else '':>9}")
        await browser.close()
    if paperless:
        await paperless.close()
    if ha:
        safe_publish_summary(ha, state, CONNECTORS.values(), env("PAPERLESS_PUBLIC_URL"))
        ha.close()
    return 1 if failures else 0


def home_assistant() -> HomeAssistant | None:
    """Le client MQTT, ou None. Un broker injoignable n'empêche pas la collecte : HA est facultatif."""
    if not os.environ.get("MQTT_HOST"):
        return None
    try:
        return HomeAssistant(
            os.environ["MQTT_HOST"],
            int(os.environ.get("MQTT_PORT", DEFAULT_MQTT_PORT)),
            os.environ.get("MQTT_USER"),
            os.environ.get("MQTT_PASSWORD"),
        )
    except OSError as e:
        logging.getLogger("openpaperless").warning("Home Assistant injoignable (%s) : collecte sans lui", e)
        return None


async def serve() -> int:
    url, token, api_token = (
        os.environ.get("PAPERLESS_URL"),
        os.environ.get("PAPERLESS_TOKEN"),
        env("API_TOKEN"),
    )
    if not url or not token or not api_token:
        print("PAPERLESS_URL, PAPERLESS_TOKEN et OPENPAPERLESS_API_TOKEN sont obligatoires en mode service")
        return 2
    data = Path(env("DATA", "/data"))
    data.mkdir(parents=True, exist_ok=True)
    default_enabled = {c.strip() for c in (env("CONNECTORS") or "").split(",") if c.strip()}
    service = Service(
        data,
        State(data / "state.sqlite"),
        Vault(data / "vault.sqlite", load_key(data)),
        Paperless(url, token),
        home_assistant(),
        default_enabled,
        screenshots=env("SCREENSHOTS"),
        # Adresse de Paperless vue du navigateur, pour les liens du tableau de bord (facultatif).
        paperless_public_url=env("PAPERLESS_PUBLIC_URL"),
    )
    service.publish_summary()  # Home Assistant a ses chiffres dès le démarrage
    runner = web.AppRunner(build_app(service, api_token))
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(env("API_PORT", str(DEFAULT_API_PORT)))).start()
    await service.schedule(float(env("INTERVAL_HOURS", str(DEFAULT_INTERVAL_HOURS))))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="openpaperless")
    parser.add_argument("--once", action="store_true", help="un seul passage, puis sortie")
    parser.add_argument("--dry-run", action="store_true", help="lister les factures sans rien déposer")
    parser.add_argument("--limit", type=int, help="au plus N nouvelles factures par connecteur")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # une ligne par requête noie le journal
    if args.once or args.dry_run:
        sys.exit(asyncio.run(run_once(args)))
    if args.limit is not None:
        parser.error("--limit ne vaut qu'avec --once ou --dry-run ; le service dépose tout")
    sys.exit(asyncio.run(serve()))


if __name__ == "__main__":
    main()
