"""Executa as soluções TypeScript via Bun e captura o resultado."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import config

MARKER = "__AOC_RESULT__"


@dataclass
class RunResult:
    answer: str | None = None
    ms: float | None = None
    expected: str | None = None
    logs: list[str] = field(default_factory=list)
    error: str | None = None


def run_solution(
    year: int, day: int, part: int, input_path: Path, on_line: Callable[[str], None] | None = None
) -> RunResult:
    bun = shutil.which("bun")
    if not bun:
        return RunResult(error="Bun não encontrado no PATH (https://bun.sh).")

    command = [bun, str(config.RUNNER_FILE), str(year), str(day), str(part), str(input_path)]
    result = RunResult()
    process = subprocess.Popen(
        command, cwd=config.ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    try:
        assert process.stdout is not None
        for line in process.stdout:
            line = line.rstrip("\n")
            if line.startswith(MARKER):
                payload = json.loads(line[len(MARKER):])
                result.answer = payload.get("answer")
                result.ms = payload.get("ms")
                result.expected = payload.get("expected")
            else:
                result.logs.append(line)
                if on_line:
                    on_line(line)
        process.wait()
    except KeyboardInterrupt:
        process.terminate()
        process.wait()
        result.error = "Execução interrompida."
        return result

    if process.returncode != 0 and result.ms is None:
        result.error = f"A solução terminou com erro (código {process.returncode})."
    return result
