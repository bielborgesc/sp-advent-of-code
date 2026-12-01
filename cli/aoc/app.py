"""Loop interativo: menus, navegação entre dias e fluxos de rodar/submeter."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from datetime import datetime

import questionary
from questionary import Choice, Separator, Style
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from . import config, game, scaffold, ui
from .client import AocClient, AocError, AuthError, NotUnlockedError
from .parsing import Status, parse_puzzle, parse_submission
from .runner import RunResult, run_solution
from .schedule import (
    days_in_year,
    default_year,
    format_delta,
    is_unlocked,
    local_time,
    next_unlock,
    now_utc,
    today_day,
    unlock_time,
)
from .state import State, local_guard

STYLE = Style(
    [
        ("qmark", "fg:#ffd700 bold"),
        ("question", "bold"),
        ("pointer", "fg:#ff5f5f bold"),
        ("highlighted", "fg:#ffd700 bold"),
        ("selected", "fg:#3fae5a"),
        ("answer", "fg:#3fae5a bold"),
    ]
)

BACK = "__back__"


class App:
    def __init__(self, year: int | None = None):
        self.console = Console()
        self.state = State.load()
        self.year = year or default_year()
        self.user: str | None = None
        self._client: AocClient | None = None

    # ---- infraestrutura ---------------------------------------------------
    def select(self, message: str, choices: list) -> object:
        answer = questionary.select(message, choices=choices, style=STYLE, qmark="🎄").ask()
        if answer is None:  # Ctrl+C
            raise KeyboardInterrupt
        return answer

    def pause(self) -> None:
        questionary.press_any_key_to_continue("Pressione qualquer tecla para continuar…", style=STYLE).ask()

    def client(self) -> AocClient:
        if self._client is None:
            session = config.get_setting(config.SESSION_KEY)
            if not session:
                self.setup_session()
                session = config.get_setting(config.SESSION_KEY)
            if not session:
                raise AuthError("Sem cookie de sessão configurado.")
            self._client = AocClient(session)
        return self._client

    def setup_session(self) -> None:
        self.console.print(
            Panel(
                Text.from_markup(
                    "O site usa um cookie chamado [bold]session[/] para saber que é você.\n\n"
                    "1. Abra [link=https://adventofcode.com]https://adventofcode.com[/] e faça login (Google).\n"
                    "2. Aperte [bold]F12[/] → aba [bold]Application[/] (Chrome) ou [bold]Storage[/] (Firefox).\n"
                    "3. Em [bold]Cookies → https://adventofcode.com[/], copie o [bold]Value[/] de [bold]session[/].\n\n"
                    "[grey70]Ele fica só no arquivo .env (fora do Git, permissão 600). "
                    "O cookie expira de tempos em tempos — quando isso acontecer eu peço de novo.[/]"
                ),
                title="🔑 Configurar sessão",
                border_style="yellow",
            )
        )
        while True:
            raw = questionary.password("Cole o cookie session (vazio para cancelar):", style=STYLE).ask()
            if not raw:
                return
            session = config.normalize_session(raw)
            with self.console.status("Validando com o site…"):
                user = AocClient(session).whoami(self.year)
            if user:
                config.save_env_value(config.SESSION_KEY, session)
                self._client = AocClient(session)
                self.user = user
                self.console.print(f"[green]✔ Logado como [bold]{user}[/]. Sessão salva em .env[/]")
                return
            self.console.print("[red]✘ O site não reconheceu esse cookie. Confira se copiou o valor inteiro.[/]")

    def handle_error(self, exc: AocError) -> None:
        if isinstance(exc, AuthError):
            self.console.print(f"[red]🔑 {exc}[/]")
            self._client = None
            if questionary.confirm("Configurar o cookie de sessão agora?", style=STYLE).ask():
                self.setup_session()
        else:
            self.console.print(f"[red]✘ {exc}[/]")

    # ---- dados de um dia --------------------------------------------------
    def fetch_puzzle(self, day: int) -> bool:
        with self.console.status(f"Buscando enunciado do dia {day}…"):
            puzzle = parse_puzzle(self.client().puzzle_html(self.year, day))
        scaffold.save_puzzle(self.year, day, puzzle)
        self.state.sync_puzzle(self.year, day, puzzle)
        self.state.save()
        return True

    def prepare_day(self, day: int) -> None:
        """Na primeira visita: baixa enunciado e input, cria solution.ts."""
        paths = scaffold.paths(self.year, day)
        try:
            if not paths["puzzle"].exists():
                self.fetch_puzzle(day)
            if not paths["input"].exists():
                with self.console.status("Baixando seu input…"):
                    scaffold.save_input(self.year, day, self.client().input_text(self.year, day))
        except AocError as exc:
            self.handle_error(exc)
            self.pause()
        scaffold.ensure_solution(self.year, day, self.state.day(self.year, day).get("title"))

    def next_part(self, day: int) -> int:
        return 1 if not self.state.is_solved(self.year, day, 1) else 2

    # ---- telas ------------------------------------------------------------
    def run(self) -> None:
        if config.get_setting(config.SESSION_KEY):
            try:
                with self.console.status("Conectando ao Polo Norte…"):
                    self.user = self.client().whoami(self.year)
            except AocError:
                pass
        try:
            self.main_menu()
        except KeyboardInterrupt:
            pass
        self.console.print("\n[green]Até amanhã, elfo! 🎅[/]")

    def main_menu(self) -> None:
        while True:
            now = now_utc()
            self.console.clear()
            ui.dashboard(self.console, self.state, self.year, self.user, now)

            choices: list = []
            today = today_day(self.year, now)
            if today:
                stars = self.state.stars(self.year, today)
                label = "✅ completo" if stars == 2 else f"{stars}/2 ⭐"
                choices.append(Choice(f"🎯 Puzzle de hoje — Dia {today} ({label})", ("day", today)))
            choices.append(Choice("📅 Escolher dia", ("pick", None)))
            upcoming = next_unlock(self.year, now)
            if upcoming:
                choices.append(Choice(f"⏳ Esperar o Dia {upcoming[0]} liberar", ("wait", upcoming)))
            choices += [
                Choice("🏆 Conquistas e níveis", ("achievements", None)),
                Choice(f"📆 Trocar ano (atual: {self.year})", ("year", None)),
                Choice("🔑 Configurar sessão", ("session", None)),
                Separator(),
                Choice("🚪 Sair", ("quit", None)),
            ]
            action, arg = self.select("O que vamos fazer?", choices)

            if action == "day":
                self.day_menu(arg)
            elif action == "pick":
                day = self.pick_day()
                if day:
                    self.day_menu(day)
            elif action == "wait":
                day = self.wait_for_unlock(*arg)
                if day:
                    self.day_menu(day)
            elif action == "achievements":
                self.console.clear()
                ui.achievements_table(self.console, self.state)
                self.pause()
            elif action == "year":
                self.pick_year()
            elif action == "session":
                self.setup_session()
                self.pause()
            elif action == "quit":
                return

    def pick_day(self) -> int | None:
        now = now_utc()
        choices: list = []
        for day in range(1, days_in_year(self.year) + 1):
            if not is_unlocked(self.year, day, now):
                when = unlock_time(self.year, day)
                choices.append(Choice(f"🔒 Dia {day:02d}  — libera {local_time(when)}", disabled="trancado"))
                continue
            stars = self.state.stars(self.year, day)
            icon = {2: "⭐⭐", 1: "⭐☆"}.get(stars, "☆☆")
            title = self.state.day(self.year, day).get("title") or ""
            choices.append(Choice(f"{icon} Dia {day:02d}  {title}", day))
        choices.append(Choice("⬅️  Voltar", BACK))
        day = self.select("Qual dia?", choices)
        return None if day == BACK else day

    def pick_year(self) -> None:
        current = default_year()
        years = list(range(current, 2014, -1))
        choices = [
            Choice(f"{y}  ({self.state.total_stars(y)}⭐)" if self.state.total_stars(y) else str(y), y)
            for y in years
        ]
        self.year = self.select("Qual ano?", choices)

    def wait_for_unlock(self, day: int, when: datetime) -> int | None:
        self.console.print("[grey70]Ctrl+C para cancelar.[/]")
        try:
            with Live(console=self.console, refresh_per_second=4, transient=True) as live:
                while (remaining := when - now_utc()).total_seconds() > 0:
                    live.update(
                        Panel(
                            Text(f"⏳ Dia {day} libera em {format_delta(remaining)}", style="bold #ffd700", justify="center"),
                            border_style="green",
                        )
                    )
                    time.sleep(0.25)
        except KeyboardInterrupt:
            return None
        time.sleep(2)  # pequena folga para o site publicar
        self.console.print(f"[bold green]🎁 Dia {day} liberado![/]")
        return day

    def day_menu(self, day: int) -> None:
        self.prepare_day(day)
        while True:
            self.console.clear()
            ui.day_header(self.console, self.state, self.year, day, now_utc())
            part = self.next_part(day)
            complete = self.state.stars(self.year, day) == 2

            choices: list = [Choice("📜 Ler enunciado", "read")]
            if not complete:
                choices += [
                    Choice(f"🧪 Testar parte {part} com o exemplo", ("example", part)),
                    Choice(f"▶️  Rodar parte {part} com o input", ("input", part)),
                    Choice(f"🚀 Submeter parte {part}", ("submit", part)),
                ]
            choices += [
                Choice("🧪 Testar outra parte com o exemplo", ("example", 3 - part)),
                Choice("▶️  Rodar outra parte com o input", ("input", 3 - part)),
            ] if complete or part == 2 else []
            if shutil.which("code"):
                choices.append(Choice("💻 Abrir no VS Code", "code"))
            choices += [
                Choice("🔄 Atualizar enunciado do site", "refresh"),
                Separator(),
                Choice("⬅️  Voltar", BACK),
            ]
            choice = self.select(f"Dia {day} — o que fazer?", choices)

            try:
                if choice == BACK:
                    return
                if choice == "read":
                    self.read_puzzle(day)
                    continue
                if choice == "code":
                    self.open_editor(day)
                    continue
                if choice == "refresh":
                    self.fetch_puzzle(day)
                    self.console.print("[green]✔ Enunciado atualizado.[/]")
                elif choice[0] == "example":
                    self.run_example(day, choice[1])
                elif choice[0] == "input":
                    self.run_input(day, choice[1])
                elif choice[0] == "submit":
                    self.submit(day, choice[1])
            except AocError as exc:
                self.handle_error(exc)
            self.pause()

    def read_puzzle(self, day: int) -> None:
        path = scaffold.paths(self.year, day)["puzzle"]
        if not path.exists():
            self.console.print("[yellow]Enunciado ainda não baixado.[/]")
            self.pause()
            return
        os.environ.setdefault("LESS", "-R")
        with self.console.pager(styles=True):
            self.console.print(Markdown(path.read_text(), code_theme="monokai"))

    def open_editor(self, day: int) -> None:
        paths = scaffold.paths(self.year, day)
        subprocess.Popen(["code", "-r", str(paths["solution"]), str(paths["puzzle"])])

    # ---- execução ---------------------------------------------------------
    def _execute(self, day: int, part: int, input_name: str) -> RunResult | None:
        paths = scaffold.paths(self.year, day)
        input_path = paths[input_name]
        if input_name == "example" and part == 2 and paths["example2"].exists():
            input_path = paths["example2"]
        if not input_path.exists():
            self.console.print(f"[yellow]Arquivo {input_path.relative_to(config.ROOT)} não existe.[/]")
            return None
        self.console.print(f"[grey58]$ bun runner/run.ts {self.year} {day} {part} {input_path.name}[/]")
        result = run_solution(
            self.year, day, part, input_path, on_line=lambda line: self.console.print(Text(f"  │ {line}", style="grey58"))
        )
        if result.error:
            self.console.print(f"[red]✘ {result.error}[/]")
            return None
        if result.answer is None:
            self.console.print(f"[yellow]A parte {part} ainda retorna undefined — implemente part{part}() no solution.ts.[/]")
            return None
        return result

    def run_example(self, day: int, part: int) -> None:
        result = self._execute(day, part, "example")
        if not result:
            return
        line = Text.assemble("Resultado: ", (result.answer, "bold"), (f"   ({result.ms:.2f} ms)", "grey58"))
        self.console.print(line)
        if result.expected is None:
            self.console.print("[grey70]Dica: preencha `expected.part%d` no solution.ts para eu conferir automaticamente.[/]" % part)
        elif result.answer == result.expected:
            self.console.print(f"[bold green]✅ Bate com o esperado ({result.expected})! Pode rodar com o input.[/]")
        else:
            self.console.print(f"[bold red]❌ Esperado {result.expected}, veio {result.answer}.[/]")

    def run_input(self, day: int, part: int) -> None:
        result = self._execute(day, part, "input")
        if not result:
            return
        self.state.record_run(self.year, day, part, result.ms or 0)
        self.state.save()
        self.console.print(
            Panel(
                Text.assemble(("Resposta: ", ""), (result.answer, "bold #ffd700"), (f"\n⚡ {result.ms:.2f} ms", "grey58")),
                title=f"▶️ Parte {part}",
                border_style="cyan",
            )
        )
        if not self.state.is_solved(self.year, day, part):
            if questionary.confirm("Submeter essa resposta?", default=False, style=STYLE).ask():
                self.submit(day, part, result.answer)

    def submit(self, day: int, part: int, answer: str | None = None) -> None:
        if part == 2 and not self.state.is_solved(self.year, day, 1):
            self.console.print("[yellow]Resolva a parte 1 primeiro.[/]")
            return
        if answer is None:
            result = self._execute(day, part, "input")
            if not result:
                return
            self.state.record_run(self.year, day, part, result.ms or 0)
            answer = result.answer
            if not questionary.confirm(f"Submeter {answer} na parte {part}?", default=True, style=STYLE).ask():
                return

        record = self.state.part(self.year, day, part)
        reason = local_guard(record, answer, now_utc())
        if reason:
            self.console.print(f"[yellow]🛑 Não enviei: {reason}[/]")
            return

        before = game.snapshot(self.state)
        with self.console.status("Enviando ao Polo Norte… 🛷"):
            outcome = parse_submission(self.client().submit(self.year, day, part, answer))
        now = now_utc()
        self.state.record_submission(self.year, day, part, answer, outcome, now)
        self.state.save()

        if outcome.status is Status.CORRECT:
            try:
                self.fetch_puzzle(day)  # traz a parte 2 / sincroniza
            except AocError:
                pass
            ui.celebrate(self.console, part, before, game.snapshot(self.state))
            if part == 1:
                self.console.print("[cyan]📜 A parte 2 foi liberada — leia o enunciado de novo![/]")
        elif outcome.status is Status.WRONG:
            hint = {"high": "📈 alta demais", "low": "📉 baixa demais"}.get(outcome.hint or "", "")
            wait = f"\n⏱️  Espere {outcome.wait_seconds // 60} min antes de tentar de novo." if outcome.wait_seconds else ""
            self.console.print(
                Panel(
                    Text(f"❄️  {answer} não é a resposta. {hint}{wait}", style="bold"),
                    title="Resposta errada",
                    border_style="red",
                )
            )
        elif outcome.status is Status.COOLDOWN:
            self.console.print(f"[yellow]⏱️  Calma! O site pede para esperar {outcome.wait_seconds or '?'}s.[/]")
        elif outcome.status is Status.ALREADY_SOLVED:
            self.console.print("[yellow]O site diz que essa parte já foi resolvida. Sincronizando…[/]")
            self.fetch_puzzle(day)
        else:
            self.console.print(Panel(outcome.message, title="Resposta do site", border_style="yellow"))
