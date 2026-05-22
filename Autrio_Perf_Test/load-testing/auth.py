"""Platform (admin) JWT cache for Setu bootstrap when tenant auth is unavailable."""

from __future__ import annotations

from typing import Any

from config import ADMIN_EMAIL, ADMIN_PASSWORD, AUTH_BASE_URL, SETU_AUTH_PATH
from token_cache import TokenCache, decode_expires_in_seconds

_token_cache = TokenCache()


def fetch_token(http_client: Any) -> tuple[str, int]:
    payload = {
        "email": ADMIN_EMAIL,
        "password": ADMIN_PASSWORD,
    }

    auth_url = f"{AUTH_BASE_URL.rstrip('/')}/{SETU_AUTH_PATH.lstrip('/')}"

    response = http_client.post(
        auth_url,
        json=payload,
        headers={
            "Content-Type": "application/json",
        },
        name="auth/platform-login",
    )

    response.raise_for_status()
    body = response.json()

    access_token = body.get("access_token") or body.get("token") or ""
    expires_in = decode_expires_in_seconds(body)
    if not access_token:
        raise ValueError("Missing access token in auth response")
    return access_token, expires_in


def get_valid_token(http_client: Any) -> str:
    return _token_cache.get_valid(lambda: fetch_token(http_client))


def invalidate_token() -> None:
    _token_cache.invalidate()
