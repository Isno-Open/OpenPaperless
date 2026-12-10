"""Registre des connecteurs. Un connecteur ajouté ici devient disponible par son `id`."""

from ..connector import Connector
from .free import Free
from .ovh import Ovh

CONNECTORS: dict[str, type[Connector]] = {c.id: c for c in (Free, Ovh)}
