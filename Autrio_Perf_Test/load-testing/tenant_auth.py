"""Tenant-scoped Parichay JWT for Abhilekh tenant APIs (create device, provision bootstrap, patch)."""

from __future__ import annotations

import requests

from config import (
    AUTH_BASE_URL,
    TENANT_AUTH_PATH,
    TENANT_ID,
    TENANT_LOGIN_EMAIL,
    TENANT_LOGIN_PASSWORD,
)
from token_cache import TokenCache, decode_expires_in_seconds

_token_cache = TokenCache()


def fetch_tenant_token() -> tuple[str, int]:
    url = f"{AUTH_BASE_URL.rstrip('/')}/{TENANT_AUTH_PATH.lstrip('/')}"
    payload = {
        "email": TENANT_LOGIN_EMAIL,
        "password": TENANT_LOGIN_PASSWORD,
        "tenant_id": TENANT_ID,
    }
    response = requests.post(
        url,
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=30,
    )
    response.raise_for_status()
    body = response.json()
    token = body.get("access_token") or body.get("token") or ""
    if not token:
        raise ValueError("tenant-login response missing access_token")
    return str(token), decode_expires_in_seconds(body)


def get_valid_tenant_token() -> str:
    return _token_cache.get_valid(fetch_tenant_token)


def invalidate_tenant_token() -> None:
    _token_cache.invalidate()
