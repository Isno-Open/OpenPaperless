"""Publication vers Home Assistant par MQTT, avec la découverte automatique.

Home Assistant crée un appareil par fournisseur, sans rien installer de son côté. Les
messages sont retenus par le broker : un Home Assistant redémarré retrouve ses valeurs
sans attendre le passage suivant.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

import paho.mqtt.client as mqtt

from .connector import Connector, Invoice

DISCOVERY_PREFIX = "homeassistant"
TOPIC_ROOT = "openpaperless"


class Status(StrEnum):
    """État d'un connecteur, tel que Home Assistant l'affiche."""

    ok = "ok"
    error = "erreur"
    code_needed = "code demandé"


@dataclass(frozen=True)
class Sensor:
    key: str
    name: str
    extra: dict


SENSORS = (
    Sensor("last_amount", "Dernière facture", {"device_class": "monetary", "unit_of_measurement": "EUR"}),
    Sensor("last_date", "Date de la dernière facture", {"device_class": "date"}),
    Sensor("last_due", "Échéance", {"device_class": "date"}),
    Sensor("total_12m", "Total sur 12 mois", {"device_class": "monetary", "unit_of_measurement": "EUR"}),
    Sensor("status", "État du connecteur", {"device_class": "enum", "options": [s.value for s in Status]}),
)


def discovery_messages(connector: type[Connector]) -> list[tuple[str, str]]:
    """Messages de découverte (sujet, contenu) d'un connecteur. Séparé du client pour être testé."""
    state_topic = f"{TOPIC_ROOT}/{connector.id}/state"
    device = {
        "identifiers": [f"openpaperless_{connector.id}"],
        "name": connector.name,
        "manufacturer": "OpenPaperless",
        "model": connector.category.value,
    }
    out = []
    for s in SENSORS:
        uid = f"openpaperless_{connector.id}_{s.key}"
        payload = {
            "name": s.name,
            "unique_id": uid,
            "object_id": uid,
            "state_topic": state_topic,
            "value_template": f"{{{{ value_json.{s.key} }}}}",
            "device": device,
            **s.extra,
        }
        out.append((f"{DISCOVERY_PREFIX}/sensor/{uid}/config", json.dumps(payload, ensure_ascii=False)))
    return out


def state_payload(status: Status, last: Invoice | None, total_12m: Decimal) -> str:
    return json.dumps(
        {
            "status": status.value,
            "last_amount": None if last is None or last.amount is None else float(last.amount),
            "last_date": None if last is None else last.issued.isoformat(),
            "last_due": None if last is None or last.due is None else last.due.isoformat(),
            "total_12m": float(total_12m),
        },
        ensure_ascii=False,
    )


class HomeAssistant:
    def __init__(self, host: str, port: int, user: str | None, password: str | None) -> None:
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="openpaperless")
        if user:
            self.client.username_pw_set(user, password)
        self.client.connect(host, port)
        self.client.loop_start()

    def announce(self, connector: type[Connector]) -> None:
        for topic, payload in discovery_messages(connector):
            self.client.publish(topic, payload, retain=True).wait_for_publish()

    def publish(self, connector: type[Connector], payload: str) -> None:
        self.client.publish(f"{TOPIC_ROOT}/{connector.id}/state", payload, retain=True).wait_for_publish()

    def close(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()
