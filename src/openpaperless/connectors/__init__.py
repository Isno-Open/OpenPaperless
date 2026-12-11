"""Registre des connecteurs. Un connecteur ajouté ici devient disponible par son `id`."""

from ..connector import Connector
from .afedim import Afedim
from .bouygues import Bouygues
from .citya import Citya
from .eau_idf import EauIdf
from .engie import Engie
from .free import Free
from .ovh import Ovh

CONNECTORS: dict[str, type[Connector]] = {c.id: c for c in (Free, Ovh, EauIdf, Afedim, Citya, Bouygues, Engie)}
