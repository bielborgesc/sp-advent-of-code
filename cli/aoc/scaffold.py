"""Cria e atualiza os arquivos da pasta de cada dia."""

from __future__ import annotations

from pathlib import Path

from . import config
from .parsing import Puzzle


def paths(year: int, day: int) -> dict[str, Path]:
    base = config.day_dir(year, day)
    return {
        "dir": base,
        "puzzle": base / "puzzle.md",
        "input": base / "input.txt",
        "example": base / "example.txt",
        "example2": base / "example2.txt",
        "solution": base / "solution.ts",
    }


def save_puzzle(year: int, day: int, puzzle: Puzzle) -> None:
    p = paths(year, day)
    p["dir"].mkdir(parents=True, exist_ok=True)
    p["puzzle"].write_text(puzzle.to_markdown(year, day))
    # Só cria o exemplo uma vez: você pode editá-lo à vontade depois.
    if puzzle.example and not p["example"].exists():
        p["example"].write_text(puzzle.example)


def save_input(year: int, day: int, text: str) -> None:
    p = paths(year, day)
    p["dir"].mkdir(parents=True, exist_ok=True)
    p["input"].write_text(text)


def ensure_solution(year: int, day: int, title: str | None) -> Path:
    p = paths(year, day)
    if not p["solution"].exists():
        p["dir"].mkdir(parents=True, exist_ok=True)
        template = (config.TEMPLATES_DIR / "solution.ts").read_text()
        p["solution"].write_text(
            template.replace("{{YEAR}}", str(year))
            .replace("{{DAY}}", str(day))
            .replace("{{TITLE}}", title or "")
        )
    return p["solution"]
