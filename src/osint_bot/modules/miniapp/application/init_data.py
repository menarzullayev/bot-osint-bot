"""Telegram Mini App initData verification (0008.60).

Algorithm from the Telegram Mini Apps docs: the key is HMAC-SHA256("WebAppData", bot_token),
the signature is HMAC-SHA256(key, data_check_string) where data_check_string is every field
except `hash`, sorted by name and joined with newlines. A stale `auth_date` is rejected.
"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from urllib.parse import parse_qsl

MAX_CLOCK_SKEW_SEC = 60


class InitDataError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class VerifiedUser:
    id: int
    username: str | None
    first_name: str | None


def verify_init_data(init_data: str, bot_token: str, max_age_sec: int, *, now: int) -> VerifiedUser:
    if not init_data or not bot_token:
        raise InitDataError("missing")

    pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=False)
    fields: dict[str, str] = {}
    for key, value in pairs:
        if key in fields:
            raise InitDataError("malformed")  # duplicate field: ambiguous, never trusted
        fields[key] = value

    received_hash = fields.pop("hash", None)
    if not received_hash:
        raise InitDataError("malformed")

    data_check_string = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise InitDataError("bad_signature")

    try:
        auth_date = int(fields.get("auth_date", ""))
    except ValueError as exc:
        raise InitDataError("malformed") from exc
    if now - auth_date > max_age_sec:
        raise InitDataError("stale")
    if auth_date - now > MAX_CLOCK_SKEW_SEC:
        raise InitDataError("future")

    try:
        user = json.loads(fields.get("user", ""))
        user_id = int(user["id"])
    except (ValueError, KeyError, TypeError) as exc:
        raise InitDataError("no_user") from exc
    return VerifiedUser(
        id=user_id,
        username=user.get("username"),
        first_name=user.get("first_name"),
    )
