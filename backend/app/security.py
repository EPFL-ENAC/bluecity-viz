"""API key check for the /api/v1 endpoints."""

import secrets
from typing import Optional

from fastapi import Header, HTTPException, status

from app.config import settings


async def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """Reject the request when the X-API-Key header does not match settings.api_key.

    Disabled when api_key is empty. The settings only allow that in development.
    """
    if not settings.api_key:
        return
    # Constant time, so the answer time says nothing about the key. On bytes,
    # because compare_digest refuses a str that is not ASCII.
    if x_api_key is None or not secrets.compare_digest(
        x_api_key.encode(), settings.api_key.encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "X-API-Key"},
        )
