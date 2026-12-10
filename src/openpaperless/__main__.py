"""Point d'entrée : `python -m openpaperless [--once] [--dry-run] [--limit N]`.

Toute la configuration passe par des variables d'environnement, listées dans le README.
Les identifiants d'un connecteur se nomment <ID>_<CLÉ> : FREE_LOGIN, FREE_PASSWORD...
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

from .connectors import CONNECTORS
from .homeassistant import HomeAssistant
from .paperless import Paperless
from .runner import run_connector, screenshots_dir
from .state import State

DEFAULT_INTERVAL_HOURS = 24
DEFAULT_MQTT_PORT = 1883


def env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(f"OPENPAPERLESS_{name}", default)


def credentials(connector_id: str, keys: tuple[str, ...]) -> dict[str, str]:
    return {k: os.environ.get(f"{connector_id.upper()}_{k.upper()}", "") for k in keys}


async def run_once(args: argparse.Namespace) -> int:
    enabled = [c.strip() for c in (env("CONNECTORS") or "").split(",") if c.strip()]
    unknown = [c for c in enabled if c not in CONNECTORS]
    if not enabled or unknown:
        print(f"OPENPAPERLESS_CONNECTORS doit lister des connecteurs parmi {sorted(CONNECTORS)} (inconnus : {unknown})")
        return 2
    state = State(Path(env("DATA", "/data")) / "state.sqlite")
    paperless = None
    if not args.dry_run:
        url, token = os.environ.get("PAPERLESS_URL"), os.environ.get("PAPERLESS_TOKEN")
        if not url or not token:
            print("PAPERLESS_URL et PAPERLESS_TOKEN sont obligatoires (sauf avec --dry-run)")
            return 2
        paperless = Paperless(url, token)
    ha = None
    if os.environ.get("MQTT_HOST") and not args.dry_run:
        ha = HomeAssistant(
            os.environ["MQTT_HOST"],
            int(os.environ.get("MQTT_PORT", DEFAULT_MQTT_PORT)),
            os.environ.get("MQTT_USER"),
            os.environ.get("MQTT_PASSWORD"),
        )
    failures = 0
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        for cid in enabled:
            cls = CONNECTORS[cid]
            connector = cls(credentials(cid, cls.credentials), screenshots_dir(env("SCREENSHOTS"), cid))
            r = await run_connector(browser, connector, state, paperless, ha, args.limit)
            failures += r.error is not None
            print(
                f"{cid} : {r.found} factures en ligne, {r.uploaded} déposées, {r.duplicates} déjà présentes"
                + (f", ERREUR {r.error}" if r.error else "")
            )
            if args.dry_run:
                for i in r.invoices:
                    print(f"  {i.issued}  {i.number:>14}  {i.amount if i.amount is not None else '':>9}")
        await browser.close()
    if paperless:
        await paperless.close()
    if ha:
        ha.close()
    return 1 if failures else 0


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
    hours = float(env("INTERVAL_HOURS", str(DEFAULT_INTERVAL_HOURS)))
    while True:
        asyncio.run(run_once(args))
        time.sleep(hours * 3600)


if __name__ == "__main__":
    main()
