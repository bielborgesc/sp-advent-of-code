from datetime import datetime, timedelta, timezone

import pytest

from aoc import game
from aoc.config import normalize_session
from aoc.parsing import Status, SubmitResult, parse_puzzle, parse_submission, parse_user
from aoc.schedule import default_year, next_unlock, today_day, unlock_time
from aoc.state import State, local_guard
from aoc.ui import _tree_rows

PUZZLE_HTML = """
<html><body>
<header><div class="user">elfo123 <span class="star-count">2*</span></div></header>
<main>
<article class="day-desc"><h2>--- Day 3: Mull It Over ---</h2>
<p>Do the <em>thing</em>.</p>
<pre><code>xmul(2,4)
mul(5,5)
</code></pre></article>
<p>Your puzzle answer was <code>161</code>.</p>
<article class="day-desc"><h2 id="part2">--- Part Two ---</h2><p>Now more.</p></article>
<p>Your puzzle answer was <code>48</code>.</p>
</main></body></html>
"""


def wrap(text: str) -> str:
    return f"<html><body><main><article><p>{text}</p></article></main></body></html>"


def test_parse_puzzle():
    puzzle = parse_puzzle(PUZZLE_HTML)
    assert puzzle.title == "Mull It Over"
    assert puzzle.answers == ["161", "48"]
    assert puzzle.example == "xmul(2,4)\nmul(5,5)\n"
    assert len(puzzle.parts_md) == 2
    md = puzzle.to_markdown(2024, 3)
    assert "# Dia 3: Mull It Over" in md and "`161`" in md and "*thing*" in md


def test_parse_user():
    assert parse_user(PUZZLE_HTML) == "elfo123"
    assert parse_user("<html><header></header></html>") is None


@pytest.mark.parametrize(
    "text, status, wait, hint",
    [
        ("That's the right answer! You are one gold star closer.", Status.CORRECT, None, None),
        ("That's not the right answer; your answer is too high. Please wait one minute before trying again.", Status.WRONG, 60, "high"),
        ("That's not the right answer; your answer is too low. please wait 5 minutes before trying again.", Status.WRONG, 300, "low"),
        ("That's not the right answer. If you're stuck...", Status.WRONG, None, None),
        ("You gave an answer too recently; you have to wait after submitting an answer before trying again. You have 4m 52s left to wait.", Status.COOLDOWN, 292, None),
        ("You gave an answer too recently. You have 31s left to wait.", Status.COOLDOWN, 31, None),
        ("You don't seem to be solving the right level. Did you already complete it?", Status.ALREADY_SOLVED, None, None),
        ("Something new", Status.UNKNOWN, None, None),
    ],
)
def test_parse_submission(text, status, wait, hint):
    result = parse_submission(wrap(text))
    assert (result.status, result.wait_seconds, result.hint) == (status, wait, hint)


def test_normalize_session():
    assert normalize_session("  session=abc123; Path=/ ") == "abc123"
    assert normalize_session('"abc123"') == "abc123"


def test_schedule():
    assert unlock_time(2026, 1) == datetime(2026, 12, 1, 5, tzinfo=timezone.utc)
    # 01/12 às 01h de Brasília (04h UTC): o evento de 2026 ainda não começou
    assert default_year(datetime(2026, 12, 1, 4, tzinfo=timezone.utc)) == 2025
    assert default_year(datetime(2026, 12, 1, 5, tzinfo=timezone.utc)) == 2026
    now = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    assert today_day(2026, now) == 3
    assert next_unlock(2026, now) == (4, unlock_time(2026, 4))
    assert next_unlock(2026, datetime(2026, 12, 20, tzinfo=timezone.utc)) is None


@pytest.mark.parametrize("total, rows", [(12, [3, 4, 5]), (25, [3, 4, 5, 6, 7]), (1, [1])])
def test_tree_rows(total, rows):
    assert _tree_rows(total) == rows


def test_submission_flow_and_guards(tmp_path):
    state = State(path=tmp_path / "s.json")
    now = unlock_time(2026, 1) + timedelta(minutes=30)
    rec = state.part(2026, 1, 1)

    state.record_submission(2026, 1, 1, "500", SubmitResult(Status.WRONG, "", 60, "high"), now)
    assert rec["high"] == 500 and rec["wrong"] == ["500"]
    assert "Aguarde" in local_guard(rec, "10", now)

    later = now + timedelta(minutes=2)
    assert "já tentou" in local_guard(rec, "500", later)
    assert "alto demais" in local_guard(rec, "600", later)
    assert local_guard(rec, "100", later) is None

    state.record_submission(2026, 1, 1, "100", SubmitResult(Status.WRONG, "", 60, "low"), later)
    assert "baixo demais" in local_guard(rec, "50", later + timedelta(minutes=5))

    state.record_submission(2026, 1, 1, "250", SubmitResult(Status.CORRECT, ""), later)
    assert state.is_solved(2026, 1, 1)
    assert "já está resolvida" in local_guard(rec, "1", later)


def test_xp_and_achievements(tmp_path):
    state = State(path=tmp_path / "s.json")
    early = unlock_time(2026, 1) + timedelta(minutes=20)
    state.record_submission(2026, 1, 1, "1", SubmitResult(Status.CORRECT, ""), early)
    # De primeira + mesmo dia: 100 + 50 + 25
    assert game.total_xp(state) == 175
    got = game.unlocked_achievements(state)
    assert {"first_star", "first_try", "early_bird"} <= got
    assert "double" not in got

    state.record_submission(2026, 1, 2, "9", SubmitResult(Status.WRONG, ""), early)
    state.record_submission(2026, 1, 2, "2", SubmitResult(Status.CORRECT, ""), early)
    assert game.total_xp(state) == 175 + 125
    assert {"double", "same_day"} <= game.unlocked_achievements(state)
    assert game.level_for(300).title == "Elfo Aprendiz"


def test_streak(tmp_path):
    state = State(path=tmp_path / "s.json")
    for day in (1, 2, 3):
        for part in (1, 2):
            state.part(2026, day, part)["answer"] = "x"
    # Dia 4 liberado mas ainda em aberto: não quebra a sequência
    assert game.current_streak(state, 2026, unlock_time(2026, 4) + timedelta(hours=1)) == 3
    assert "streak3" in game.unlocked_achievements(state)
    # Dia 4 passou sem completar e o dia 5 abriu: sequência zera
    assert game.current_streak(state, 2026, unlock_time(2026, 5) + timedelta(hours=1)) == 0
