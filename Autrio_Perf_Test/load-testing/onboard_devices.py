#!/usr/bin/env python3
"""
Onboard N devices: tenant-login -> create device -> provision bootstrap secret -> bind release.
Writes devices_pool.json (and initial device_bootstrap_state.json) for Locust.
Configure via environment / .env (see .env.example).
"""

from __future__ import annotations

import json
import sys
from typing import Any

import requests

from paths import ensure_root_on_path, resolve_data_path

ensure_root_on_path()

from config import (  # noqa: E402
    ABHILEKH_API_BASE,
    ABHILEKH_DEVICE_BOOTSTRAP_PATH_TEMPLATES,
    ACTIVE_RELEASE_ID,
    DEVICE_BOOTSTRAP_PROVISION_REASON,
    DEVICE_METADATA_JSON,
    DEVICE_SECRETS_STATE_JSON,
    DEVICE_STATUS_TYPE,
    DEVICES_POOL_JSON,
    ONBOARD_BIND_BEFORE_BOOTSTRAP,
    ONBOARD_BIND_RELEASE_OPTIONAL,
    ONBOARD_DEVICE_COUNT,
    TENANT_ID,
    VARIANT_ID,
)
from data_generator import generate_vin  # noqa: E402
from device_pool import write_pool_and_state  # noqa: E402
from tenant_auth import get_valid_tenant_token, invalidate_tenant_token  # noqa: E402


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def _tenant_request(
    method: str,
    url: str,
    token: str,
    *,
    timeout: int = 60,
    **kwargs: Any,
) -> requests.Response:
    response = requests.request(
        method,
        url,
        headers=_headers(token),
        timeout=timeout,
        **kwargs,
    )
    if response.status_code == 401:
        invalidate_tenant_token()
    return response


def _extract_device_id(body: dict[str, Any]) -> str:
    """Prefer device_id over id — some APIs use id for a different resource."""
    for key in ("device_id", "deviceId", "id"):
        val = body.get(key)
        if val:
            return str(val)
    nested = body.get("data")
    if isinstance(nested, dict):
        for key in ("device_id", "deviceId", "id"):
            val = nested.get(key)
            if val:
                return str(val)
    raise ValueError(f"Could not parse device id from response: {body}")


def _extract_bootstrap_secret(body: dict[str, Any]) -> str:
    for key in (
        "bootstrap_secret",
        "plaintext_bootstrap_secret",
        "bootstrap_secret_plaintext",
        "secret",
    ):
        val = body.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    if isinstance(body.get("data"), dict):
        return _extract_bootstrap_secret(body["data"])
    raise ValueError(f"Could not parse bootstrap_secret from provision response: {body}")


def _extract_bootstrap_secret_optional(body: dict[str, Any]) -> str | None:
    try:
        return _extract_bootstrap_secret(body)
    except ValueError:
        return None


def create_device(token: str, vin: str) -> tuple[str, str | None]:
    url = f"{ABHILEKH_API_BASE.rstrip('/')}/api/v1/tenants/{TENANT_ID}/devices"
    metadata = json.loads(DEVICE_METADATA_JSON) if DEVICE_METADATA_JSON.strip() else {}
    payload: dict[str, Any] = {
        "tenant_id": TENANT_ID,
        "variant_id": VARIANT_ID,
        "vin": vin,
        "status_type": DEVICE_STATUS_TYPE,
        "device_metadata": metadata,
    }
    response = _tenant_request("POST", url, token, json=payload)
    response.raise_for_status()
    body = response.json()
    device_id = _extract_device_id(body)
    secret = _extract_bootstrap_secret_optional(body)
    return device_id, secret


def _bootstrap_provision_urls(device_id: str) -> list[str]:
    base = ABHILEKH_API_BASE.rstrip("/")
    parts = [part.strip() for part in ABHILEKH_DEVICE_BOOTSTRAP_PATH_TEMPLATES.split(",") if part.strip()]
    urls: list[str] = []
    for template in parts:
        path = template.format(tenant_id=TENANT_ID, device_id=device_id)
        if not path.startswith("/"):
            path = "/" + path
        urls.append(f"{base}{path}")
    return urls


def fetch_device_bootstrap_secret(token: str, device_id: str) -> str | None:
    """Some deployments expose the plaintext secret on GET device (dev only)."""
    url = f"{ABHILEKH_API_BASE.rstrip('/')}/api/v1/tenants/{TENANT_ID}/devices/{device_id}"
    response = _tenant_request("GET", url, token)
    if response.status_code != 200:
        return None
    return _extract_bootstrap_secret_optional(response.json())


def provision_bootstrap(token: str, device_id: str) -> str:
    payload = {"reason": DEVICE_BOOTSTRAP_PROVISION_REASON}
    last_response: requests.Response | None = None
    for url in _bootstrap_provision_urls(device_id):
        response = _tenant_request("POST", url, token, json=payload)
        last_response = response
        if response.status_code == 404:
            continue
        response.raise_for_status()
        return _extract_bootstrap_secret(response.json())
    if last_response is not None:
        last_response.raise_for_status()
    raise RuntimeError("No bootstrap provision URL candidates configured")


def bind_release(token: str, device_id: str) -> None:
    url = (
        f"{ABHILEKH_API_BASE.rstrip('/')}/api/v1/tenants/{TENANT_ID}/devices/{device_id}"
    )
    payload = {
        "variant_id": VARIANT_ID,
        "active_release_id": ACTIVE_RELEASE_ID,
    }
    response = _tenant_request("PATCH", url, token, json=payload)
    if response.status_code == 404:
        response = _tenant_request("PUT", url, token, json=payload)
    try:
        response.raise_for_status()
    except requests.HTTPError:
        if ONBOARD_BIND_RELEASE_OPTIONAL:
            print(
                f"Warning: bind_release failed ({response.status_code}) for device {device_id}; continuing.",
                file=sys.stderr,
            )
            return
        raise


def run_onboarding(count: int) -> list[dict[str, Any]]:
    pool: list[dict[str, Any]] = []
    for index in range(count):
        vin = generate_vin()
        token = get_valid_tenant_token()
        try:
            device_id, secret_from_create = create_device(token, vin)
        except requests.HTTPError:
            token = get_valid_tenant_token()
            device_id, secret_from_create = create_device(token, vin)

        if ONBOARD_BIND_BEFORE_BOOTSTRAP:
            try:
                bind_release(token, device_id)
            except requests.HTTPError:
                token = get_valid_tenant_token()
                bind_release(token, device_id)

        if secret_from_create:
            secret = secret_from_create
        else:
            secret = None
            try:
                secret = provision_bootstrap(token, device_id)
            except (requests.HTTPError, RuntimeError):
                token = get_valid_tenant_token()
                try:
                    secret = provision_bootstrap(token, device_id)
                except (requests.HTTPError, RuntimeError):
                    secret = None
            if not secret:
                secret = fetch_device_bootstrap_secret(token, device_id)
        if secret is None or secret == "":
            raise RuntimeError(
                "Could not obtain bootstrap_secret (create response, provision POST, or GET device). "
                "Set ABHILEKH_DEVICE_BOOTSTRAP_PATH_TEMPLATES to your Abhilekh route or use seed_devices_pool.py."
            )

        if not ONBOARD_BIND_BEFORE_BOOTSTRAP:
            try:
                bind_release(token, device_id)
            except requests.HTTPError:
                token = get_valid_tenant_token()
                bind_release(token, device_id)

        pool.append(
            {
                "vin": vin,
                "bootstrap_secret": secret,
                "device_id": device_id,
            }
        )
        print(f"[{index + 1}/{count}] onboarded vin={vin} device_id={device_id}")

    return pool


def main() -> None:
    count = ONBOARD_DEVICE_COUNT
    if count < 1:
        print("ONBOARD_DEVICE_COUNT must be >= 1", file=sys.stderr)
        sys.exit(1)
    if not TENANT_ID or not VARIANT_ID or not ACTIVE_RELEASE_ID:
        print("TENANT_ID, VARIANT_ID, ACTIVE_RELEASE_ID must be set", file=sys.stderr)
        sys.exit(1)

    pool = run_onboarding(count)

    pool_path = resolve_data_path(DEVICES_POOL_JSON)
    state_path = resolve_data_path(DEVICE_SECRETS_STATE_JSON)
    write_pool_and_state(pool_path, state_path, pool)
    print(f"Wrote {pool_path}")
    print(f"Wrote {state_path}")


if __name__ == "__main__":
    main()
