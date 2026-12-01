"""Gamificação: XP, níveis, sequência e conquistas — tudo derivado do State."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

from .schedule import days_in_year, unlock_time, unlocked_days
from .state import State

STAR_XP = 100
FIRST_TRY_XP = 50
SAME_DAY_XP = 25

LEVELS = [
    (0, "Elfo Estagiário"),
    (300, "Elfo Aprendiz"),
    (700, "Ajudante de Oficina"),
    (1200, "Engenheiro de Trenó"),
    (1800, "Guardião das Estrelas"),
    (2500, "Mestre Elfo"),
    (3400, "Lenda do Polo Norte"),
    (4500, "Braço Direito do Papai Noel"),
]


def _solved_parts(state: State):
    """Gera (ano, dia, parte, registro) para cada parte resolvida."""
    for year in state.years():
        days = state.data["years"][str(year)].get("days", {})
        for day_key, day in days.items():
            for part_key, record in day.get("parts", {}).items():
                if record.get("answer"):
                    yield year, int(day_key), int(part_key), record


def part_xp(year: int, day: int, record: dict) -> int:
    xp = STAR_XP
    if record.get("synced") or not record.get("solved_at"):
        return xp
    if not record.get("wrong"):
        xp += FIRST_TRY_XP
    solved_at = datetime.fromisoformat(record["solved_at"])
    if solved_at - unlock_time(year, day) < timedelta(days=1):
        xp += SAME_DAY_XP
    return xp


def total_xp(state: State) -> int:
    return sum(part_xp(y, d, r) for y, d, _, r in _solved_parts(state))


@dataclass
class Level:
    number: int
    title: str
    floor: int
    next_at: int | None


def level_for(xp: int) -> Level:
    index = max(i for i, (threshold, _) in enumerate(LEVELS) if xp >= threshold)
    floor, title = LEVELS[index]
    next_at = LEVELS[index + 1][0] if index + 1 < len(LEVELS) else None
    return Level(index + 1, title, floor, next_at)


def _complete_days(state: State, year: int) -> list[int]:
    return [d for d in range(1, days_in_year(year) + 1) if state.stars(year, d) == 2]


def _longest_run(days: list[int]) -> int:
    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous is not None and day == previous + 1 else 1
        best = max(best, run)
        previous = day
    return best


def current_streak(state: State, year: int, now: datetime | None = None) -> int:
    """Dias completos (2⭐) seguidos até o dia liberado mais recente.

    O dia de hoje ainda em aberto não quebra a sequência.
    """
    available = unlocked_days(year, now)
    if not available:
        return 0
    day = available[-1]
    if state.stars(year, day) < 2:
        day -= 1
    streak = 0
    while day >= 1 and state.stars(year, day) == 2:
        streak += 1
        day -= 1
    return streak


@dataclass
class Achievement:
    key: str
    emoji: str
    name: str
    description: str
    check: Callable[[State], bool]


def _any_part(state: State, predicate) -> bool:
    return any(predicate(y, d, p, r) for y, d, p, r in _solved_parts(state))


def _within(record: dict, year: int, day: int, delta: timedelta) -> bool:
    if record.get("synced") or not record.get("solved_at"):
        return False
    return datetime.fromisoformat(record["solved_at"]) - unlock_time(year, day) < delta


ACHIEVEMENTS = [
    Achievement("first_star", "⭐", "Primeira Estrela", "Ganhe sua primeira estrela.",
                lambda s: _any_part(s, lambda *_: True)),
    Achievement("double", "🌟", "Dobradinha", "Complete as duas partes de um dia.",
                lambda s: any(_complete_days(s, y) for y in s.years())),
    Achievement("first_try", "🎯", "De Primeira", "Acerte uma parte sem nenhum erro.",
                lambda s: _any_part(s, lambda y, d, p, r: not r.get("synced") and r.get("solved_at") and not r["wrong"])),
    Achievement("stubborn", "🐏", "Cabeça-Dura", "Acerte depois de 3 ou mais erros.",
                lambda s: _any_part(s, lambda y, d, p, r: len(r.get("wrong", [])) >= 3)),
    Achievement("early_bird", "🦉", "Coruja", "Ganhe uma estrela na 1ª hora após liberar (02h–03h).",
                lambda s: _any_part(s, lambda y, d, p, r: _within(r, y, d, timedelta(hours=1)))),
    Achievement("same_day", "📅", "Em Dia", "Complete um dia inteiro nas primeiras 24h.",
                lambda s: any(
                    all(_within(s.part(y, d, p), y, d, timedelta(days=1)) for p in (1, 2))
                    for y in s.years() for d in _complete_days(s, y))),
    Achievement("turbo", "⚡", "Turbo", "Uma solução que roda o input em menos de 10 ms.",
                lambda s: _any_part(s, lambda y, d, p, r: r.get("best_ms") is not None and r["best_ms"] < 10)),
    Achievement("streak3", "🔥", "Aquecendo", "3 dias completos seguidos.",
                lambda s: any(_longest_run(_complete_days(s, y)) >= 3 for y in s.years())),
    Achievement("streak7", "☄️", "Imparável", "7 dias completos seguidos.",
                lambda s: any(_longest_run(_complete_days(s, y)) >= 7 for y in s.years())),
    Achievement("full_tree", "🎄", "Árvore Acesa", "Todas as estrelas de um ano.",
                lambda s: any(len(_complete_days(s, y)) == days_in_year(y) for y in s.years())),
]


def unlocked_achievements(state: State) -> set[str]:
    return {a.key for a in ACHIEVEMENTS if a.check(state)}


@dataclass
class Snapshot:
    xp: int
    level: Level
    achievements: set[str]


def snapshot(state: State) -> Snapshot:
    xp = total_xp(state)
    return Snapshot(xp, level_for(xp), unlocked_achievements(state))
