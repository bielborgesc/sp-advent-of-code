"""Transforma o HTML do site em dados: enunciado em Markdown e resultado de submissões."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from bs4 import BeautifulSoup
from markdownify import markdownify


@dataclass
class Puzzle:
    title: str
    parts_md: list[str]
    answers: list[str] = field(default_factory=list)
    example: str | None = None

    @property
    def stars(self) -> int:
        return len(self.answers)

    def to_markdown(self, year: int, day: int) -> str:
        chunks = [
            f"# Dia {day}: {self.title}",
            f"<https://adventofcode.com/{year}/day/{day}>",
        ]
        for index, part in enumerate(self.parts_md):
            chunks.append(part)
            if index < len(self.answers):
                chunks.append(f"> ⭐ Resposta da parte {index + 1}: `{self.answers[index]}`")
        return "\n\n".join(chunks) + "\n"


def parse_puzzle(html: str) -> Puzzle:
    soup = BeautifulSoup(html, "html.parser")
    articles = soup.select("article.day-desc")
    if not articles:
        raise ValueError("Enunciado não encontrado na página.")

    heading = articles[0].find("h2")
    raw_title = heading.get_text(strip=True) if heading else ""
    title = re.sub(r"^-+\s*|\s*-+$", "", raw_title)
    title = re.sub(r"^Day \d+:\s*", "", title).strip() or "Sem título"

    parts_md = [
        markdownify(str(article), heading_style="ATX", bullets="-").strip()
        for article in articles
    ]

    answers = []
    for paragraph in soup.find_all("p"):
        if paragraph.get_text().strip().startswith("Your puzzle answer was"):
            code = paragraph.find("code")
            if code:
                answers.append(code.get_text())

    first_pre = articles[0].find("pre")
    example = first_pre.get_text() if first_pre else None

    return Puzzle(title=title, parts_md=parts_md, answers=answers, example=example)


def parse_user(html: str) -> str | None:
    """Nome do usuário logado no cabeçalho do site, ou None se deslogado."""
    soup = BeautifulSoup(html, "html.parser")
    user = soup.select_one("header div.user")
    if not user:
        return None
    for star in user.select(".star-count, .supporter-badge"):
        star.extract()
    name = user.get_text(" ", strip=True)
    return name or None


class Status(Enum):
    CORRECT = "correct"
    WRONG = "wrong"
    COOLDOWN = "cooldown"
    ALREADY_SOLVED = "already_solved"
    UNKNOWN = "unknown"


@dataclass
class SubmitResult:
    status: Status
    message: str
    wait_seconds: int | None = None
    hint: str | None = None  # "high" | "low"


def parse_submission(html: str) -> SubmitResult:
    soup = BeautifulSoup(html, "html.parser")
    node = soup.find("article") or soup
    text = re.sub(r"\s+", " ", node.get_text(" ", strip=True)).replace("’", "'")
    message = re.sub(r"\s*\[Return to .*?\]\s*", " ", text).strip()

    if "That's the right answer" in text:
        return SubmitResult(Status.CORRECT, message)

    if "That's not the right answer" in text:
        hint = "high" if "too high" in text else "low" if "too low" in text else None
        wait = None
        match = re.search(r"wait (one|\d+) minutes?", text)
        if match:
            amount = match.group(1)
            wait = 60 if amount == "one" else int(amount) * 60
        return SubmitResult(Status.WRONG, message, wait, hint)

    if "You gave an answer too recently" in text:
        match = re.search(r"You have (?:(\d+)m )?(\d+)s left to wait", text)
        wait = None
        if match:
            wait = int(match.group(1) or 0) * 60 + int(match.group(2))
        return SubmitResult(Status.COOLDOWN, message, wait)

    if "You don't seem to be solving the right level" in text:
        return SubmitResult(Status.ALREADY_SOLVED, message)

    return SubmitResult(Status.UNKNOWN, message)
