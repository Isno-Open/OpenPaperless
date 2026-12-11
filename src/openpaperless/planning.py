"""Quand repasser chez un fournisseur : autour de la date où sa prochaine facture est attendue.

Un passage, c'est une connexion au site, et parfois un code de sécurité quand la session a
expiré. Passer chaque jour chez tous les fournisseurs, c'est des connexions inutiles et des
codes demandés pour rien. Le rythme d'un fournisseur se lit dans ses propres documents :
l'écart habituel entre deux d'entre eux donne la date attendue du suivant, et le service ne
passe que dans une fenêtre autour de cette date, chaque jour jusqu'à ce qu'il arrive.

Fonctions pures, sans horloge : `now` est toujours passé.
"""

from __future__ import annotations

import os
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from decimal import Decimal
from itertools import pairwise
from statistics import median
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MIN_GAP = timedelta(days=7)
"""Deux documents plus proches (une facture et son avoir) ne disent rien du rythme."""
GAPS_USED = 12
"""Écarts récents retenus : un fournisseur qui change de rythme est suivi en un an."""
MARGIN_MIN = timedelta(days=2)
MARGIN_SHARE = 0.1
"""Fenêtre autour de la date attendue : 10 % de la période, au moins deux jours."""
RETRY = timedelta(days=1)
"""Dans la fenêtre, après un échec, ou sans historique : un passage par jour."""
LATE_RETRY = timedelta(days=7)
"""Document en retard d'une demi-période : le fournisseur a peut-être changé, une fois par semaine."""
MAX_SILENCE = timedelta(days=31)
"""Au moins un passage par mois : avoirs et documents hors rythme finissent par être vus."""
DAY_STARTS = time(9)
DAY_ENDS = time(21)
"""Heures locales des passages : un code de sécurité se demande quand quelqu'un peut le lire."""


def period(issued: list[date]) -> timedelta | None:
    """L'écart médian entre les documents récents ; None si l'historique ne dit rien."""
    days = sorted(set(issued))
    gaps = [b - a for a, b in pairwise(days) if b - a >= MIN_GAP][-GAPS_USED:]
    return median(gaps) if gaps else None


def expected(issued: list[date]) -> date | None:
    """La date attendue du prochain document."""
    p = period(issued)
    return None if p is None else max(issued) + p


AMOUNTS_USED = 3
"""Montants récents retenus pour prévoir le prochain : assez pour lisser un mois hors norme."""


def expected_amount(amounts: list[tuple[date, Decimal | None]]) -> Decimal | None:
    """Le montant habituel : médiane des derniers montants positifs (un avoir n'est pas le rythme)."""
    recent = [a for _, a in sorted(amounts, key=lambda x: x[0]) if a is not None and a > 0][-AMOUNTS_USED:]
    return median(recent) if recent else None


def local_zone() -> tzinfo:
    """Le fuseau de l'utilisateur : TZ du conteneur (le compose le règle), sinon UTC."""
    name = os.environ.get("TZ")
    try:
        return ZoneInfo(name) if name else UTC
    except (ZoneInfoNotFoundError, ValueError):
        return UTC


def today() -> date:
    """La date du jour chez l'utilisateur : le mois et les échéances sont les siens, pas ceux de l'UTC."""
    return datetime.now(local_zone()).date()


def is_daytime(at: datetime, tz: tzinfo) -> bool:
    """`at` tombe-t-il de jour, à l'heure locale `tz` ?"""
    return DAY_STARTS <= at.astimezone(tz).time() < DAY_ENDS


def daytime(at: datetime, tz: tzinfo) -> datetime:
    """`at`, ou le début de la journée suivante (heure locale `tz`) s'il tombe la nuit."""
    local = at.astimezone(tz)
    if local.time() < DAY_STARTS:
        return datetime.combine(local.date(), DAY_STARTS, tzinfo=tz)
    if local.time() >= DAY_ENDS:
        return datetime.combine(local.date() + timedelta(days=1), DAY_STARTS, tzinfo=tz)
    return at


def next_check(issued: list[date], last_run: datetime | None, last_ok: bool, now: datetime, tz: tzinfo) -> datetime:
    """Le prochain passage d'un connecteur, toujours de jour à l'heure locale `tz` : un passage
    peut demander un code, et une demande faite la nuit expire sans réponse. `now` et
    `last_run` sont des dates avec fuseau."""
    if last_run is None:
        return now
    if not last_ok:
        return daytime(last_run + RETRY, tz)
    p, due = period(issued), expected(issued)
    if p is None or due is None:
        return daytime(last_run + RETRY, tz)
    margin = max(MARGIN_MIN, p * MARGIN_SHARE)
    opens = datetime.combine(due - margin, DAY_STARTS, tzinfo=tz)
    safety = last_run + MAX_SILENCE
    if last_run < opens:
        return daytime(min(opens, safety), tz)
    late = now.astimezone(tz).date() > due + p / 2
    return daytime(min(last_run + (LATE_RETRY if late else RETRY), safety), tz)
