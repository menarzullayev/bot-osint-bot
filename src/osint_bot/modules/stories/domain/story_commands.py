import re
from dataclasses import dataclass
from typing import Literal

CommandName = Literal["add", "remove", "list", "status"]

COMMAND_RE = re.compile(r"^\.(add|remove|list|status)(?:\s+(.+))?$", re.IGNORECASE)
_COMMANDS: tuple[CommandName, ...] = ("add", "remove", "list", "status")


def _as_command(name: str) -> CommandName:
    # COMMAND_RE only matches these four words, so this never raises for parsed input.
    for command in _COMMANDS:
        if command == name:
            return command
    raise ValueError(f"unknown command: {name}")


@dataclass
class ParsedCommand:
    command: CommandName
    raw_arg: str | None = None


@dataclass
class TargetRef:
    target_key: str
    target_id: int | None
    target_username: str | None
    lookup: str | int


def parse_command(text: str) -> ParsedCommand | None:
    text = (text or "").strip()
    match = COMMAND_RE.match(text)
    if not match:
        return None
    command = _as_command(match.group(1).lower())
    raw_arg = match.group(2)
    if raw_arg:
        raw_arg = raw_arg.strip()
    return ParsedCommand(command=command, raw_arg=raw_arg or None)


def parse_target_arg(arg: str) -> TargetRef:
    arg = arg.strip()
    if arg.startswith("@"):
        username = arg.lstrip("@").lower()
        return TargetRef(
            target_key=f"username:{username}",
            target_id=None,
            target_username=username,
            lookup=username,
        )
    if arg.isdigit():
        target_id = int(arg)
        return TargetRef(
            target_key=f"id:{target_id}",
            target_id=target_id,
            target_username=None,
            lookup=target_id,
        )
    raise ValueError("Target `@username` yoki raqamli `user_id` bo'lishi kerak.")


def validate_command(parsed: ParsedCommand) -> str | None:
    if parsed.command in ("add", "remove", "status") and not parsed.raw_arg:
        return f"`.{parsed.command}` uchun target kerak. Masalan: `.{parsed.command} @username`"
    if parsed.command in ("add", "remove", "status") and parsed.raw_arg:
        try:
            parse_target_arg(parsed.raw_arg)
        except ValueError as e:
            return str(e)
    return None


def filter_new_story_ids(story_ids: list[int], last_story_id: int) -> list[int]:
    new_ids = [sid for sid in story_ids if sid > last_story_id]
    new_ids.sort()
    return new_ids
