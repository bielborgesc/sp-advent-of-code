"""Calendário do evento: quando cada dia libera e quantos dias o ano tem."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/Sao_Paulo")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def days_in_year(year: int) -> int:
    """A partir de 2025 o evento passou a ter 12 dias (antes eram 25)."""
    override = os.environ.get("AOC_DAYS")
    if override and override.isdigit():
        return int(override)
    return 12 if year >= 2025 else 25


def unlock_time(year: int, day: int) -> datetime:
    """Cada puzzle libera à meia-noite de Nova York (UTC-5) = 05:00 UTC."""
    return datetime(year, 12, day, 5, 0, tzinfo=timezone.utc)


def is_unlocked(year: int, day: int, now: datetime | None = None) -> bool:
    return (now or now_utc()) >= unlock_time(year, day)


def unlocked_days(year: int, now: datetime | None = None) -> list[int]:
    return [d for d in range(1, days_in_year(year) + 1) if is_unlocked(year, d, now)]


def next_unlock(year: int, now: datetime | None = None) -> tuple[int, datetime] | None:
    now = now or now_utc()
    for day in range(1, days_in_year(year) + 1):
        when = unlock_time(year, day)
        if when > now:
            return day, when
    return None


def default_year(now: datetime | None = None) -> int:
    now = now or now_utc()
    return now.year if now >= unlock_time(now.year, 1) else now.year - 1


def today_day(year: int, now: datetime | None = None) -> int | None:
    """Dia mais recente liberado, se o evento estiver acontecendo agora."""
    now = now or now_utc()
    days = unlocked_days(year, now)
    if not days:
        return None
    last = days[-1]
    if now - unlock_time(year, last) < timedelta(days=1):
        return last
    return None


def format_delta(delta: timedelta) -> str:
    total = max(0, int(delta.total_seconds()))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    clock = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{days}d {clock}" if days else clock


def local_time(when: datetime) -> str:
    return when.astimezone(LOCAL_TZ).strftime("%d/%m %H:%M")
