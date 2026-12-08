"""Research CLI: MTProto lookups by user id, group id or username, all given as arguments.

Replaces the one-off osint-research scripts (0008.21a). Nothing about a person is stored
in the code: targets are arguments, the session is read from a file named by an env var
(outside the repository), and outputs go to a folder named on the command line.
"""

import argparse
import asyncio
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from pyrogram import Client
from pyrogram.raw.functions.stories.get_peer_stories import GetPeerStories

SESSION_FILE_ENV = "RESEARCH_SESSION_FILE"
API_ID_ENV = "TELEGRAM_API_ID"
API_HASH_ENV = "TELEGRAM_API_HASH"


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def load_session_string(path: str) -> str:
    text = Path(path).read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("session file is empty")
    return text


def make_client(session_file: str) -> Client:
    return Client(
        "osint_research",
        session_string=load_session_string(session_file),
        api_id=int(os.environ[API_ID_ENV]),
        api_hash=os.environ[API_HASH_ENV],
        in_memory=True,
    )


async def find_member(client: Client, group_id: int, user_id: int) -> Any:
    """Scan the group members until user_id; returns the ChatMember or None."""
    async for member in client.get_chat_members(group_id):
        user = getattr(member, "user", None)
        if user is not None and user.id == user_id:
            return member
    return None


async def cmd_find_member(client: Client, args: argparse.Namespace) -> str:
    member = await find_member(client, args.group_id, args.user_id)
    if member is None:
        return "user not found in the group"
    user = member.user
    return (
        f"found user: name={user.first_name} {user.last_name or ''} "
        f"username={user.username} status={member.status}"
    )


async def cmd_count_stories(client: Client, args: argparse.Namespace) -> str:
    await find_member(client, args.group_id, args.user_id)  # warms the peer cache
    peer = await client.resolve_peer(args.user_id)
    stories = await client.invoke(GetPeerStories(peer=peer))
    active = len(stories.stories.stories) if getattr(stories, "stories", None) else 0
    return f"active_stories={active}"


async def cmd_raw_user(client: Client, args: argparse.Namespace) -> str:
    member = await find_member(client, args.group_id, args.user_id)
    if member is None:
        return "user not found in the group"
    peer = await client.resolve_peer(args.user_id)
    text = f"=== USER ===\n{member.user}\n\n=== CHAT MEMBER ===\n{member}\n\n=== PEER ===\n{peer}"
    await asyncio.to_thread(_write_text, Path(args.out), text)
    return f"written to {args.out}"


async def cmd_raw_group(client: Client, args: argparse.Namespace) -> str:
    chat = await client.get_chat(args.group_id)
    peer = await client.resolve_peer(args.group_id)
    text = f"=== CHAT ===\n{chat}\n\n=== PEER ===\n{peer}"
    await asyncio.to_thread(_write_text, Path(args.out), text)
    return f"written to {args.out}"


async def cmd_photos(client: Client, args: argparse.Namespace) -> str:
    save_dir = Path(args.save_dir)
    await asyncio.to_thread(_ensure_dir, save_dir)
    count = 0
    async for photo in client.get_chat_photos(args.user_id):
        count += 1
        await client.download_media(
            photo.big_file_id, file_name=str(save_dir / f"photo_{count}.jpg")
        )
    return f"downloaded={count}"


async def cmd_last_photo(client: Client, args: argparse.Namespace) -> str:
    save_dir = Path(args.save_dir)
    await asyncio.to_thread(_ensure_dir, save_dir)
    async for message in client.get_chat_history(args.username, limit=args.limit):
        if message.photo:
            path = await client.download_media(
                message.photo.file_id,
                file_name=str(save_dir / f"photo_{message.id}.jpg"),
            )
            return f"downloaded={path}"
    return "no photo in the last messages"


COMMANDS: dict[str, Callable[[Client, argparse.Namespace], Awaitable[str]]] = {
    "find-member": cmd_find_member,
    "count-stories": cmd_count_stories,
    "raw-user": cmd_raw_user,
    "raw-group": cmd_raw_group,
    "photos": cmd_photos,
    "last-photo": cmd_last_photo,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="osint-research", description=__doc__)
    parser.add_argument(
        "--session-file",
        default=os.environ.get(SESSION_FILE_ENV, ""),
        help=f"file with the session string (default: ${SESSION_FILE_ENV})",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("find-member", "count-stories", "raw-user", "photos"):
        p = sub.add_parser(name)
        p.add_argument(
            "--group-id", type=int, required=name in ("find-member", "count-stories", "raw-user")
        )
        p.add_argument("--user-id", type=int, required=True)
        if name == "raw-user":
            p.add_argument("--out", type=Path, required=True)
        if name == "photos":
            p.add_argument("--save-dir", required=True)
    raw_group = sub.add_parser("raw-group")
    raw_group.add_argument("--group-id", type=int, required=True)
    raw_group.add_argument("--out", type=Path, required=True)
    last = sub.add_parser("last-photo")
    last.add_argument("--username", required=True)
    last.add_argument("--limit", type=int, default=10)
    last.add_argument("--save-dir", required=True)
    return parser


async def run(argv: list[str] | None = None) -> str:
    args = build_parser().parse_args(argv)
    if not args.session_file:
        raise SystemExit(f"no session file: pass --session-file or set {SESSION_FILE_ENV}")
    client = make_client(args.session_file)
    await client.start()
    try:
        return await COMMANDS[args.command](client, args)
    finally:
        await client.stop()


def main() -> None:
    print(asyncio.run(run()))


if __name__ == "__main__":
    main()
