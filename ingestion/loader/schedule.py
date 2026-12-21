"""Heure simulée d'un run et délai de dépôt (accord d'interface, sections 7 et 10).

`--run-date D` désigne la journée d'exploitation D. Son run a lieu à J+1, 4 h, heure de Paris
(l'heure limite du manifeste) : il voit tous les manifestes déposés jusque-là. `run_day.py --date`
aura le même sens.

Les conversions passent par `zoneinfo` (Europe/Paris), jamais par un décalage fixe : l'heure d'hiver
commence le 25 octobre 2026, dans la période simulée.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
DEADLINE = time(4, 0)
LATE_DELIVERY_DAYS = 7


def run_cutoff_utc(run_business_date: date) -> datetime:
    """Heure du run de la journée D, en UTC : J+1 à 4 h, heure de Paris."""
    local = datetime.combine(run_business_date + timedelta(days=1), DEADLINE, tzinfo=PARIS)
    return local.astimezone(UTC)


def is_visible(deposited_at_utc: datetime, run_business_date: date) -> bool:
    """Un manifeste est visible si son dépôt simulé a eu lieu avant ou à l'heure du run."""
    return deposited_at_utc <= run_cutoff_utc(run_business_date)


def last_delivery_date(business_date: date) -> date:
    """Dernier jour, heure de Paris, pour un dépôt tardif ou un rectificatif : J+7 inclus."""
    return business_date + timedelta(days=LATE_DELIVERY_DAYS)


def within_delivery_window(business_date: date, deposited_at_utc: datetime) -> bool:
    return deposited_at_utc.astimezone(PARIS).date() <= last_delivery_date(business_date)


def parse_utc(text: str) -> datetime:
    """`AAAA-MM-JJTHH:MM:SSZ` en datetime UTC. Refuse une heure sans fuseau."""
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError(f"heure sans fuseau : {text}")
    return value.astimezone(UTC)
