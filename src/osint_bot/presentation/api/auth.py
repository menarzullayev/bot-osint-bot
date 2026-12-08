"""FastAPI dependency: every /api call carries Telegram Mini App initData (0008.60).

Clients send `Authorization: tma <initData>` (the raw launch string from Telegram.WebApp.initData).
"""

import time
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from osint_bot.infrastructure.config import settings
from osint_bot.modules.miniapp.application.init_data import (
    InitDataError,
    VerifiedUser,
    verify_init_data,
)
from osint_bot.modules.miniapp.application.rate_limit import SlidingWindowLimiter

request_limiter = SlidingWindowLimiter(settings.api_requests_per_minute)


async def require_init_data(
    authorization: Annotated[str | None, Header()] = None,
) -> VerifiedUser:
    scheme, _, raw = (authorization or "").partition(" ")
    if scheme != "tma":
        raise HTTPException(status_code=401, detail="missing initData")
    try:
        user = verify_init_data(
            raw,
            settings.bot_token,
            settings.miniapp_init_data_max_age_sec,
            now=int(time.time()),
        )
    except InitDataError as exc:
        raise HTTPException(status_code=401, detail=f"invalid initData: {exc.reason}") from exc
    if not request_limiter.allow(user.id):
        raise HTTPException(status_code=429, detail="rate limit exceeded")
    return user


VerifiedUserDep = Annotated[VerifiedUser, Depends(require_init_data)]
