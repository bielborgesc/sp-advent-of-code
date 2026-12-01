"""Renderização no terminal: árvore de estrelas, painéis e celebrações."""

from __future__ import annotations

import random
import time
from datetime import datetime

from rich.align import Align
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from . import game
from .schedule import days_in_year, format_delta, is_unlocked, local_time, next_unlock, unlock_time
from .state import State

GOLD = "bold #ffd700"
SILVER = "bold #c0c0ff"
OPEN = "#3fae5a"
LOCKED = "grey35"
TRUNK = "#8b5a2b"


def _tree_rows(total: int) -> list[int]:
    """Larguras crescentes (formato de árvore) que somam exatamente `total`."""
    k = 1
    while k * (k + 1) // 2 < total:
        k += 1
    widths = list(range(1, k + 1))
    excess = sum(widths) - total
    while excess > 0:
        top = widths[0]
        if top <= excess:
            widths.pop(0)
            excess -= top
        else:
            widths[0] -= excess
            excess = 0
    return widths


def day_style(state: State, year: int, day: int, now: datetime) -> str:
    if not is_unlocked(year, day, now):
        return LOCKED
    return {2: GOLD, 1: SILVER}.get(state.stars(year, day), OPEN)


def star_tree(state: State, year: int, now: datetime) -> Group:
    total = days_in_year(year)
    all_done = state.total_stars(year) == total * 2
    lines: list[Text] = [Text("★", style=GOLD if all_done else "yellow")]
    day = 1
    for width in _tree_rows(total):
        row = Text("/ ", style="green")
        for i in range(width):
            if i:
                row.append(" ")
            row.append(f"{day:02d}", style=day_style(state, year, day, now))
            day += 1
        row.append(" \\", style="green")
        lines.append(row)
    lines.append(Text("▐█▌", style=TRUNK))
    return Group(*(Align.center(line) for line in lines))


def xp_bar(xp: int, level: game.Level, width: int = 22) -> Text:
    if level.next_at is None:
        return Text("█" * width + "  MÁX", style=GOLD)
    span = level.next_at - level.floor
    filled = int(width * (xp - level.floor) / span)
    bar = Text("█" * filled, style="#ffd700") + Text("░" * (width - filled), style="grey35")
    return bar + Text(f"  {xp}/{level.next_at} XP", style="grey70")


def dashboard(console: Console, state: State, year: int, user: str | None, now: datetime) -> None:
    snap = game.snapshot(state)
    total = days_in_year(year)

    stats = Table.grid(padding=(0, 1))
    stats.add_column(justify="right")
    stats.add_column()
    if user:
        stats.add_row("👤", Text(user, style="bold"))
    stats.add_row("⭐", Text(f"{state.total_stars(year)}/{total * 2} estrelas em {year}", style=GOLD))
    stats.add_row("🎖️", Text(f"Nível {snap.level.number} · {snap.level.title}", style="bold cyan"))
    stats.add_row("", xp_bar(snap.xp, snap.level))
    stats.add_row("🔥", f"Sequência: {game.current_streak(state, year, now)} dia(s)")
    stats.add_row("🏆", f"Conquistas: {len(snap.achievements)}/{len(game.ACHIEVEMENTS)}")
    upcoming = next_unlock(year, now)
    if upcoming:
        day, when = upcoming
        stats.add_row("⏳", f"Dia {day} libera em {format_delta(when - now)} ({local_time(when)})")
    else:
        stats.add_row("🎁", "Todos os dias liberados!")

    legend = Text.assemble(
        ("■", GOLD), " 2⭐  ", ("■", SILVER), " 1⭐  ", ("■", OPEN), " aberto  ", ("■", LOCKED), " trancado"
    )
    layout = Table.grid(padding=(0, 4))
    layout.add_column(min_width=30)
    layout.add_column()
    layout.add_row(Group(star_tree(state, year, now), Text(), Align.center(legend)), stats)

    console.print(
        Panel(layout, title=f"[bold red]🎄 ADVENT OF CODE {year} 🎄[/]", border_style="green", padding=(1, 2))
    )


def day_header(console: Console, state: State, year: int, day: int, now: datetime) -> None:
    info = state.day(year, day)
    title = info.get("title") or "?"
    table = Table.grid(padding=(0, 2))
    for part in (1, 2):
        record = state.part(year, day, part)
        if record["answer"]:
            status = Text(f"⭐ {record['answer']}", style=GOLD)
            if record["wrong"]:
                status.append(f"  ({len(record['wrong']) + 1} tentativas)", style="grey58")
        elif part == 2 and not state.is_solved(year, day, 1):
            status = Text("🔒 libera após a parte 1", style=LOCKED)
        else:
            status = Text("○ em aberto", style=OPEN)
            if record["wrong"]:
                status.append(f"  ✗ {', '.join(record['wrong'][-3:])}", style="red")
            bounds = []
            if record["low"] is not None:
                bounds.append(f"> {record['low']}")
            if record["high"] is not None:
                bounds.append(f"< {record['high']}")
            if bounds:
                status.append(f"  (resposta {' e '.join(bounds)})", style="yellow")
        if record["best_ms"] is not None:
            status.append(f"  ⚡ {record['best_ms']:.2f} ms", style="grey58")
        table.add_row(Text(f"Parte {part}", style="bold"), status)

    since = now - unlock_time(year, day)
    subtitle = f"liberado há {format_delta(since)}" if since.total_seconds() > 0 else ""
    console.print(
        Panel(table, title=f"[bold]📅 Dia {day}: {title}[/]", subtitle=subtitle, border_style="cyan")
    )


CONFETTI = "✦✧★☆✶✷❄❅❆•·*"
COLORS = ["red", "green", "yellow", "magenta", "cyan", "#ffd700", "white"]


def _confetti(width: int) -> Text:
    text = Text()
    for _ in range(width):
        if random.random() < 0.35:
            text.append(random.choice(CONFETTI), style=random.choice(COLORS))
        else:
            text.append(" ")
    return text


def celebrate(
    console: Console,
    part: int,
    before: game.Snapshot,
    after: game.Snapshot,
) -> None:
    width = min(console.width, 60)
    banner = Panel(
        Align.center(Text(f"⭐  RESPOSTA CORRETA! PARTE {part}  ⭐", style=GOLD)),
        border_style="#ffd700",
        width=width,
    )
    with Live(console=console, refresh_per_second=12, transient=True) as live:
        for _ in range(18):
            live.update(Group(_confetti(width), _confetti(width), banner, _confetti(width), _confetti(width)))
            time.sleep(0.08)
    console.print(banner)

    gained = after.xp - before.xp
    console.print(Align.center(Text(f"+{gained} XP", style="bold green")), width=width)
    if after.level.number > before.level.number:
        console.print(
            Panel(
                Align.center(Text(f"🎉 SUBIU DE NÍVEL! Agora você é {after.level.title} (nível {after.level.number})", style="bold magenta")),
                border_style="magenta",
                width=width,
            )
        )
    for key in sorted(after.achievements - before.achievements):
        achievement = next(a for a in game.ACHIEVEMENTS if a.key == key)
        console.print(
            Panel(
                Text.assemble((f"{achievement.emoji}  {achievement.name}\n", "bold yellow"), (achievement.description, "grey70")),
                title="🏆 Conquista desbloqueada",
                border_style="yellow",
                width=width,
            )
        )


def achievements_table(console: Console, state: State) -> None:
    unlocked = game.unlocked_achievements(state)
    table = Table(title="🏆 Conquistas", border_style="yellow", show_lines=False)
    table.add_column("", justify="center")
    table.add_column("Conquista")
    table.add_column("Como ganhar", style="grey70")
    for achievement in game.ACHIEVEMENTS:
        got = achievement.key in unlocked
        table.add_row(
            achievement.emoji if got else "🔒",
            Text(achievement.name, style="bold yellow" if got else "grey50"),
            achievement.description,
        )
    console.print(table)

    levels = Table(title="🎖️ Níveis", border_style="cyan")
    levels.add_column("Nível", justify="right")
    levels.add_column("Título")
    levels.add_column("XP", justify="right")
    current = game.level_for(game.total_xp(state)).number
    for index, (threshold, title) in enumerate(game.LEVELS, start=1):
        style = "bold cyan" if index == current else ("white" if index < current else "grey50")
        levels.add_row(str(index), Text(title, style=style), str(threshold))
    console.print(levels)
    console.print(
        Text(
            f"XP: ⭐ {game.STAR_XP} por estrela · 🎯 +{game.FIRST_TRY_XP} se acertar de primeira · "
            f"📅 +{game.SAME_DAY_XP} se resolver nas primeiras 24h",
            style="grey70",
        )
    )
