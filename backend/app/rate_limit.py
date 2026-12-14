"""A limit on the calls per minute, for the endpoints that cost CPU.

The counters live in memory. This is exact because the backend runs as one
process: with more replicas, each one would count alone.
"""

import math
import time
from collections import deque
from typing import Callable, Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request, status

from app.config import settings

WINDOW_S = 60.0


class SlidingWindow:
    """The time of the last calls, per key.

    Only called from the event loop, so it needs no lock.
    """

    def __init__(self, window_s: float = WINDOW_S, clock: Callable[[], float] = time.monotonic):
        self._window_s = window_s
        self._clock = clock
        self._calls: Dict[Tuple[str, str], Deque[float]] = {}
        self._next_sweep = 0.0

    def hit(self, key: Tuple[str, str], limit: int) -> Optional[float]:
        """Count one call. Over the limit, give the seconds to wait instead."""
        now = self._clock()
        self._sweep(now)
        calls = self._calls.setdefault(key, deque())
        while calls and calls[0] <= now - self._window_s:
            calls.popleft()
        if len(calls) >= limit:
            return calls[0] + self._window_s - now
        calls.append(now)
        return None

    def _sweep(self, now: float) -> None:
        """Forget the clients that stopped calling, once per window."""
        if now < self._next_sweep:
            return
        self._next_sweep = now + self._window_s
        old = now - self._window_s
        self._calls = {key: calls for key, calls in self._calls.items() if calls[-1] > old}

    def clear(self) -> None:
        self._calls.clear()


limiter = SlidingWindow()


def rate_limit(name: str) -> Callable:
    """A dependency that limits one endpoint, with the setting `rate_limit_<name>`.

    The IP is the one uvicorn gives. Behind a proxy it is the real client only
    when FORWARDED_ALLOW_IPS names that proxy. Without it everybody shares one
    counter.
    """
    setting = f"rate_limit_{name}"

    async def check(request: Request) -> None:
        limit = getattr(settings, setting)
        if limit <= 0:
            return
        ip = request.client.host if request.client else ""
        wait = limiter.hit((name, ip), limit)
        if wait is None:
            return
        seconds = max(1, math.ceil(wait))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "rate_limited",
                "message": f"Too many requests. Try again in {seconds} s.",
            },
            headers={"Retry-After": str(seconds)},
        )

    return check
