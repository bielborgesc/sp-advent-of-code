"""Progresso local (.aoc/state.json): estrelas, tentativas, cooldowns e recordes."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from . import config
from .parsing import Puzzle, Status, SubmitResult

PartRecord = dict[str, Any]


def _as_int(value: str) -> int | None:
    try:
        return int(value.strip())
    except ValueError:
        return None


class State:
    def __init__(self, data: dict[str, Any] | None = None, path: Path = config.STATE_FILE):
        self.data = data or {"years": {}}
        self.path = path

    @classmethod
    def load(cls, path: Path = config.STATE_FILE) -> "State":
        if path.exists():
            return cls(json.loads(path.read_text()), path)
        return cls(path=path)

    def save(self) -> None:
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False))

    # ---- acesso -----------------------------------------------------------
    def years(self) -> list[int]:
        return sorted(int(y) for y in self.data["years"])

    def day(self, year: int, day: int) -> dict[str, Any]:
        days = self.data["years"].setdefault(str(year), {}).setdefault("days", {})
        return days.setdefault(str(day), {"title": None, "parts": {}})

    def part(self, year: int, day: int, part: int) -> PartRecord:
        parts = self.day(year, day)["parts"]
        return parts.setdefault(
            str(part),
            {
                "answer": None,
                "solved_at": None,
                "wrong": [],
                "low": None,
                "high": None,
                "cooldown_until": None,
                "best_ms": None,
                "synced": False,
            },
        )

    def is_solved(self, year: int, day: int, part: int) -> bool:
        """Só leitura: não cria registros para dias ainda não jogados."""
        days = self.data["years"].get(str(year), {}).get("days", {})
        record = days.get(str(day), {}).get("parts", {}).get(str(part), {})
        return bool(record.get("answer"))

    def stars(self, year: int, day: int) -> int:
        return sum(self.is_solved(year, day, p) for p in (1, 2))

    def total_stars(self, year: int) -> int:
        days = self.data["years"].get(str(year), {}).get("days", {})
        return sum(self.stars(year, int(d)) for d in days)

    # ---- atualizações -----------------------------------------------------
    def sync_puzzle(self, year: int, day: int, puzzle: Puzzle) -> None:
        """Respostas que o site já mostra (ex.: resolvidas em outro computador)."""
        self.day(year, day)["title"] = puzzle.title
        for index, answer in enumerate(puzzle.answers, start=1):
            record = self.part(year, day, index)
            if not record["answer"]:
                record["answer"] = answer
                record["synced"] = True

    def record_run(self, year: int, day: int, part: int, ms: float) -> None:
        record = self.part(year, day, part)
        if record["best_ms"] is None or ms < record["best_ms"]:
            record["best_ms"] = round(ms, 3)

    def record_submission(
        self, year: int, day: int, part: int, answer: str, result: SubmitResult, now: datetime
    ) -> None:
        record = self.part(year, day, part)
        if result.status is Status.CORRECT:
            record["answer"] = answer
            record["solved_at"] = now.isoformat()
            record["cooldown_until"] = None
        elif result.status is Status.WRONG:
            if answer not in record["wrong"]:
                record["wrong"].append(answer)
            number = _as_int(answer)
            if number is not None and result.hint == "high":
                record["high"] = number if record["high"] is None else min(record["high"], number)
            if number is not None and result.hint == "low":
                record["low"] = number if record["low"] is None else max(record["low"], number)
        if result.wait_seconds:
            record["cooldown_until"] = (now + timedelta(seconds=result.wait_seconds)).isoformat()


def local_guard(record: PartRecord, answer: str, now: datetime) -> str | None:
    """Motivo para NÃO enviar a resposta, evitando punição de espera à toa."""
    if record["answer"]:
        return f"Essa parte já está resolvida (resposta {record['answer']})."
    if record["cooldown_until"]:
        until = datetime.fromisoformat(record["cooldown_until"])
        if until > now:
            seconds = int((until - now).total_seconds())
            return f"Aguarde {seconds}s antes de tentar de novo (penalidade do site)."
    if answer in record["wrong"]:
        return f"Você já tentou {answer} e o site disse que estava errado."
    number = _as_int(answer)
    if number is not None:
        if record["high"] is not None and number >= record["high"]:
            return f"{answer} ≥ {record['high']}, que já foi indicado como alto demais."
        if record["low"] is not None and number <= record["low"]:
            return f"{answer} ≤ {record['low']}, que já foi indicado como baixo demais."
    return None
