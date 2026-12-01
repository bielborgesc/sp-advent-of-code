"""Acesso HTTP ao adventofcode.com, com identificação e limite de ritmo."""

from __future__ import annotations

import time

import requests

from . import config
from .parsing import parse_user


class AocError(Exception):
    pass


class AuthError(AocError):
    """Cookie de sessão ausente, inválido ou expirado."""


class NotUnlockedError(AocError):
    """O puzzle ainda não foi liberado."""


class AocClient:
    MIN_INTERVAL = 3.0  # segundos entre requisições, mesmo entre execuções do CLI
    _stamp = config.STATE_DIR / "last_request"

    def __init__(self, session: str):
        self.http = requests.Session()
        self.http.headers.update(
            {"User-Agent": config.USER_AGENT, "Cookie": f"session={session}"}
        )

    def _throttle(self) -> None:
        try:
            last = float(self._stamp.read_text())
        except (OSError, ValueError):
            last = 0.0
        wait = self.MIN_INTERVAL - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        config.STATE_DIR.mkdir(exist_ok=True)
        self._stamp.write_text(str(time.time()))

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        self._throttle()
        try:
            response = self.http.request(
                method, f"{config.BASE_URL}{path}", timeout=20, allow_redirects=False, **kwargs
            )
        except requests.RequestException as exc:
            raise AocError(f"Falha de rede: {exc}") from exc
        if response.status_code == 404:
            raise NotUnlockedError("Esse puzzle ainda não foi liberado.")
        if response.status_code in (400, 401, 403) or response.is_redirect:
            raise AuthError("Sessão inválida ou expirada.")
        if response.status_code >= 500:
            raise AocError(f"O site respondeu com erro {response.status_code}. Tente em instantes.")
        return response

    def puzzle_html(self, year: int, day: int) -> str:
        return self._request("GET", f"/{year}/day/{day}").text

    def input_text(self, year: int, day: int) -> str:
        return self._request("GET", f"/{year}/day/{day}/input").text

    def submit(self, year: int, day: int, part: int, answer: str) -> str:
        data = {"level": str(part), "answer": answer}
        return self._request("POST", f"/{year}/day/{day}/answer", data=data).text

    def whoami(self, year: int) -> str | None:
        try:
            return parse_user(self._request("GET", f"/{year}").text)
        except AuthError:
            return None
