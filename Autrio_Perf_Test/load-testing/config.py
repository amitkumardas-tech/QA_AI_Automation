"""Environment-backed configuration for Setu load testing and device onboarding."""

from __future__ import annotations

import os
from pathlib import Path


def _load_dotenv_file() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    env_path = Path(__file__).resolve().parent / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)


_load_dotenv_file()


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    return int(value)


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    return float(value)


def _first_env(*names: str, default: str = "") -> str:
    """Return the first non-empty env value among names (in order)."""
    for name in names:
        value = os.getenv(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return default


SETU_BASE_URL = os.getenv("SETU_BASE_URL", "http://localhost:8002")
SETU_BOOTSTRAP_PATH = os.getenv("SETU_BOOTSTRAP_PATH", "/api/v1/bootstrap")
AUTH_BASE_URL = _first_env("AUTH_BASE_URL", "PARICHAY_BASE", default="http://localhost:8000")
SETU_AUTH_PATH = os.getenv("SETU_AUTH_PATH", "/api/v1/auth/platform-login")

ADMIN_EMAIL = _first_env("SETU_ADMIN_EMAIL", "PLATFORM_EMAIL", default="admin@drivestream.com")
ADMIN_PASSWORD = _first_env("SETU_ADMIN_PASSWORD", "PLATFORM_PASSWORD", default="password")
BOOTSTRAP_SECRET = os.getenv("SETU_BOOTSTRAP_SECRET", "plain-text-secret")

# Tenant login (Abhilekh onboarding + optional Setu bootstrap Authorization)
TENANT_AUTH_PATH = os.getenv("TENANT_AUTH_PATH", "/api/v1/auth/tenant-login")
TENANT_LOGIN_EMAIL = _first_env("TENANT_LOGIN_EMAIL", "TENANT_EMAIL", default="")
TENANT_LOGIN_PASSWORD = _first_env("TENANT_LOGIN_PASSWORD", "TENANT_PASSWORD", default="")
TENANT_ID = os.getenv("TENANT_ID", "")

# Abhilekh public API base (tenant device CRUD — not internal /internal/v1 prefix)
ABHILEKH_API_BASE = _first_env("ABHILEKH_API_BASE", "ABHILEKH_BASE", default="http://localhost:8003")
VARIANT_ID = os.getenv("VARIANT_ID", "")
ACTIVE_RELEASE_ID = _first_env("ACTIVE_RELEASE_ID", "RELEASE_ID", default="")
DEVICE_STATUS_TYPE = os.getenv("DEVICE_STATUS_TYPE", "in_field")
DEVICE_METADATA_JSON = os.getenv(
    "DEVICE_METADATA_JSON",
    '{"model": "perf", "product_type": "vehicle"}',
)
DEVICE_BOOTSTRAP_PROVISION_REASON = os.getenv("DEVICE_BOOTSTRAP_PROVISION_REASON", "perf_seed")
# Comma-separated path templates; placeholders {tenant_id}, {device_id}. Tried in order until 2xx.
ABHILEKH_DEVICE_BOOTSTRAP_PATH_TEMPLATES = os.getenv(
    "ABHILEKH_DEVICE_BOOTSTRAP_PATH_TEMPLATES",
    "/api/v1/tenants/{tenant_id}/devices/{device_id}/bootstrap,"
    "/internal/v1/tenants/{tenant_id}/devices/{device_id}/bootstrap",
)
# If true, PATCH release before POST bootstrap provision (some stacks require it).
ONBOARD_BIND_BEFORE_BOOTSTRAP = _env_bool("ONBOARD_BIND_BEFORE_BOOTSTRAP", False)
# If PATCH/PUT bind returns an error, continue when bootstrap secret is already known (dev stacks).
ONBOARD_BIND_RELEASE_OPTIONAL = _env_bool("ONBOARD_BIND_RELEASE_OPTIONAL", False)

if os.getenv("ONBOARD_DEVICE_COUNT") is not None:
    ONBOARD_DEVICE_COUNT = _env_int("ONBOARD_DEVICE_COUNT", 10)
elif os.getenv("N") is not None:
    ONBOARD_DEVICE_COUNT = _env_int("N", 10)
else:
    ONBOARD_DEVICE_COUNT = 10

DEVICES_POOL_JSON = os.getenv("DEVICES_POOL_JSON", "devices_pool.json")
DEVICE_SECRETS_STATE_JSON = os.getenv("DEVICE_SECRETS_STATE_JSON", "device_bootstrap_state.json")

# Manual pool seeding (seed_devices_pool.py)
MANUAL_VIN = os.getenv("MANUAL_VIN", "").strip()
MANUAL_BOOTSTRAP_SECRET = os.getenv("MANUAL_BOOTSTRAP_SECRET", "").strip()
MANUAL_DEVICE_ID = os.getenv("MANUAL_DEVICE_ID", "").strip() or None

USE_DEVICE_POOL = _env_bool("USE_DEVICE_POOL", False)
SETU_BOOTSTRAP_USE_AUTH = _env_bool("SETU_BOOTSTRAP_USE_AUTH", False)

TOTAL_USERS = _env_int("LOCUST_USERS", 10)
SPAWN_RATE = _env_float("LOCUST_SPAWN_RATE", 1.0)
RUN_TIME = os.getenv("LOCUST_RUN_TIME", "1m")

WAIT_MIN_SECONDS = _env_float("LOCUST_WAIT_MIN", 0.05)
WAIT_MAX_SECONDS = _env_float("LOCUST_WAIT_MAX", 0.30)

SLA_P95_MS = _env_int("SLA_P95_MS", 300)
SLA_ERROR_RATE_PERCENT = _env_float("SLA_ERROR_RATE_PERCENT", 1.0)

PRECHECK_ENABLED = _env_bool("PRECHECK_ENABLED", True)
PRECHECK_VIN = os.getenv("PRECHECK_VIN", "TESTVIN0000000001")
PRECHECK_TIMEOUT_SECONDS = _env_float("PRECHECK_TIMEOUT_SECONDS", 10.0)
