"""Research CLI: argument handling and lookups with a fake client (no network, no real ids)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from pyrogram import Client

from osint_bot.modules.research import cli

EXAMPLE_USER_ID = 123
EXAMPLE_GROUP_ID = -100123


class FakeClient:
    def __init__(self, members: list[object]) -> None:
        self._members = members
        self.downloads: list[str] = []

    async def get_chat_members(self, chat_id: int) -> object:
        for member in self._members:
            yield member

    async def resolve_peer(self, peer_id: int) -> str:
        return f"peer:{peer_id}"

    async def download_media(self, file_id: str, file_name: str) -> str:
        self.downloads.append(file_name)
        return file_name


def member(user_id: int, username: str | None = None) -> SimpleNamespace:
    user = SimpleNamespace(id=user_id, first_name="Example", last_name=None, username=username)
    return SimpleNamespace(user=user, status="member")


async def test_find_member_returns_the_matching_member() -> None:
    client = FakeClient([member(1), member(EXAMPLE_USER_ID, "example_user")])
    found = await cli.find_member(cast(Client, client), EXAMPLE_GROUP_ID, EXAMPLE_USER_ID)
    assert found is not None
    assert found.user.username == "example_user"


async def test_find_member_returns_none_when_absent() -> None:
    client = FakeClient([member(1)])
    assert await cli.find_member(cast(Client, client), EXAMPLE_GROUP_ID, EXAMPLE_USER_ID) is None


def test_session_file_is_read_and_must_not_be_empty(tmp_path: Path) -> None:
    good = tmp_path / "session.txt"
    good.write_text("  abc  \n", encoding="utf-8")
    assert cli.load_session_string(str(good)) == "abc"
    empty = tmp_path / "empty.txt"
    empty.write_text("   ", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        cli.load_session_string(str(empty))


def test_parser_requires_a_known_command_and_its_targets() -> None:
    args = cli.build_parser().parse_args(
        [
            "--session-file",
            "s.txt",
            "raw-user",
            "--group-id",
            "-100",
            "--user-id",
            "123",
            "--out",
            "o.txt",
        ]
    )
    assert args.command == "raw-user"
    assert args.user_id == 123
    assert args.out == Path("o.txt")
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--session-file", "s.txt", "nope"])
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--session-file", "s.txt", "photos", "--group-id", "1"])
