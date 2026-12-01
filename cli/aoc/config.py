"""Caminhos do projeto e leitura/escrita do arquivo .env."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT / ".env"
STATE_DIR = ROOT / ".aoc"
STATE_FILE = STATE_DIR / "state.json"
TEMPLATES_DIR = ROOT / "templates"
RUNNER_FILE = ROOT / "runner" / "run.ts"

BASE_URL = "https://adventofcode.com"
# O criador do AoC pede que ferramentas automatizadas se identifiquem.
USER_AGENT = "github.com/bielborgesc/sp-advent-of-code (CLI pessoal, python-requests)"

SESSION_KEY = "AOC_SESSION"


def load_env(path: Path = ENV_FILE) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def get_setting(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name) or load_env().get(name) or default


def save_env_value(name: str, value: str, path: Path = ENV_FILE) -> None:
    lines = path.read_text().splitlines() if path.exists() else []
    out: list[str] = []
    found = False
    for line in lines:
        if line.split("=", 1)[0].strip() == name:
            out.append(f"{name}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        out.append(f"{name}={value}")
    path.write_text("\n".join(out) + "\n")
    path.chmod(0o600)


def normalize_session(raw: str) -> str:
    """Aceita o valor puro ou colado como 'session=abc...'."""
    value = raw.strip().strip('"').strip("'")
    if value.lower().startswith("session="):
        value = value.split("=", 1)[1]
    return value.split(";", 1)[0].strip()


def day_dir(year: int, day: int) -> Path:
    return ROOT / str(year) / f"day{day:02d}"
