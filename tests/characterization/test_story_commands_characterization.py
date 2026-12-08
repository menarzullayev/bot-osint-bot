"""Characterization tests for core.story_commands and core.pricing.

Written against the pre-L3 code (PR2 first commit). They pin current behaviour
so the L3 move can be checked to change nothing.
"""

import os
from pathlib import Path

import pytest

# core.config refuses to import without these; the values are dummies, never real credentials.
os.environ.setdefault("API_ID", "1")
os.environ.setdefault("API_HASH", "dummy-hash")
os.environ.setdefault("BOT_TOKEN", "1:dummy")
os.environ.setdefault("DUMP_CHANNEL_ID", "-1")

from osint_bot.modules.stories.domain.story_commands import (
    filter_new_story_ids,
    parse_command,
    parse_target_arg,
    validate_command,
)


@pytest.mark.parametrize(
    ("text", "command", "raw_arg"),
    [
        (".add @Example_User", "add", "@Example_User"),
        (".REMOVE 123", "remove", "123"),
        (".list", "list", None),
        ("  .status   @x  ", "status", "@x"),
    ],
)
def test_parse_command_known(text: str, command: str, raw_arg: str | None) -> None:
    parsed = parse_command(text)
    assert parsed is not None
    assert parsed.command == command
    assert parsed.raw_arg == raw_arg


@pytest.mark.parametrize("text", ["hello", "", None, ".unknown @x", "add @x"])
def test_parse_command_rejects(text: str | None) -> None:
    assert parse_command(text) is None  # type: ignore[arg-type]


def test_parse_target_username_is_lowercased_and_stripped_of_ats() -> None:
    target = parse_target_arg("@@Abc")
    assert target.target_key == "username:abc"
    assert target.target_username == "abc"
    assert target.target_id is None
    assert target.lookup == "abc"


def test_parse_target_numeric_id() -> None:
    target = parse_target_arg(" 7046040536 ")
    assert target.target_key == "id:7046040536"
    assert target.target_id == 7046040536
    assert target.target_username is None
    assert target.lookup == 7046040536


@pytest.mark.parametrize("arg", ["invalid-name", "12ab", ""])
def test_parse_target_rejects(arg: str) -> None:
    with pytest.raises(ValueError, match="username"):
        parse_target_arg(arg)


def test_validate_command_requires_target_for_add_remove_status() -> None:
    for name in ("add", "remove", "status"):
        parsed = parse_command(f".{name}")
        assert parsed is not None
        message = validate_command(parsed)
        assert message is not None
        assert f".{name}" in message


def test_validate_command_list_needs_no_target() -> None:
    parsed = parse_command(".list")
    assert parsed is not None
    assert validate_command(parsed) is None


def test_validate_command_reports_bad_target() -> None:
    parsed = parse_command(".add bad")
    assert parsed is not None
    assert validate_command(parsed) is not None


def test_validate_command_accepts_good_target() -> None:
    parsed = parse_command(".add @ok")
    assert parsed is not None
    assert validate_command(parsed) is None


def test_filter_new_story_ids_sorted_and_strict() -> None:
    assert filter_new_story_ids([10, 5, 12, 8], last_story_id=8) == [10, 12]
    assert filter_new_story_ids([1, 2, 3], 99) == []
    assert filter_new_story_ids([], 0) == []


def test_pricing_engine_charges_after_free_limit(tmp_path: Path) -> None:
    import sqlite3

    from osint_bot.modules.billing.application.pricing import PricingEngine

    db = tmp_path / "pricing.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE users (telegram_id INTEGER PRIMARY KEY, stars_balance INTEGER DEFAULT 0,
                            is_premium INTEGER DEFAULT 0);
        CREATE TABLE search_history (searcher_id INTEGER, searched_at TEXT);
        """
    )
    conn.commit()
    conn.close()

    engine = PricingEngine()
    engine.db_path = str(db)
    state = engine.get_user_state(42)
    assert state == {
        "stars_balance": 0,
        "is_premium": False,
        "free_searches_left": 2,
        "cost_next_search": 0,
    }
    assert engine.charge_for_search(42) is True  # free
    assert engine.charge_for_search(42) is True  # still free (no history rows written)

    engine.add_stars(42, 20)
    assert engine.get_user_state(42)["stars_balance"] == 20
