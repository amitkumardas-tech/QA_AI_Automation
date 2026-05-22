"""Locust load test for Setu POST /api/v1/bootstrap with optional device pool and secret rotation."""

from __future__ import annotations

import json
import logging
import sys
import threading
import uuid
from typing import Any

import requests
from locust import HttpUser, between, events, task
from locust.runners import LocalRunner, MasterRunner, WorkerRunner

from auth import get_valid_token, invalidate_token
from config import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    AUTH_BASE_URL,
    BOOTSTRAP_SECRET,
    DEVICE_SECRETS_STATE_JSON,
    DEVICES_POOL_JSON,
    PRECHECK_ENABLED,
    PRECHECK_TIMEOUT_SECONDS,
    PRECHECK_VIN,
    SETU_AUTH_PATH,
    SETU_BASE_URL,
    SETU_BOOTSTRAP_PATH,
    SETU_BOOTSTRAP_USE_AUTH,
    SLA_ERROR_RATE_PERCENT,
    SLA_P95_MS,
    SPAWN_RATE,
    TOTAL_USERS,
    USE_DEVICE_POOL,
    WAIT_MAX_SECONDS,
    WAIT_MIN_SECONDS,
)
from data_generator import generate_vin
from device_pool import merge_pool_with_state, save_state_from_pool
from paths import resolve_data_path

try:
    from tenant_auth import get_valid_tenant_token, invalidate_tenant_token
except ImportError:  # pragma: no cover
    get_valid_tenant_token = None  # type: ignore[assignment,misc]
    invalidate_tenant_token = None  # type: ignore[assignment,misc]


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("setu-locust")

DEVICE_POOL: list[dict[str, Any]] = []
_STATE_PATH = resolve_data_path(DEVICE_SECRETS_STATE_JSON)
_POOL_LOCK = threading.Lock()
_ASSIGN_LOCK = threading.Lock()
_ASSIGN_SEQ = 0


def _response_has_required_fields(body: dict[str, Any]) -> bool:
    if body.get("device_token") and body.get("mqtt_config"):
        return True
    if body.get("access_token") and ("mqtt_broker_host" in body or "enrichment" in body):
        return True
    return False


def _extract_next_bootstrap_secret(body: dict[str, Any]) -> str | None:
    value = body.get("next_bootstrap_secret")
    if value is None:
        return None
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _set_process_exit_code(environment: Any, code: int) -> None:
    if environment.process_exit_code is None:
        environment.process_exit_code = code
    else:
        environment.process_exit_code = max(environment.process_exit_code, code)


def _load_device_pool() -> None:
    global DEVICE_POOL
    if not USE_DEVICE_POOL:
        DEVICE_POOL = []
        return
    pool_path = resolve_data_path(DEVICES_POOL_JSON)
    state_path = resolve_data_path(DEVICE_SECRETS_STATE_JSON)
    DEVICE_POOL = merge_pool_with_state(pool_path, state_path)
    if not DEVICE_POOL:
        logger.error(
            "USE_DEVICE_POOL=true but no devices loaded. Run: python onboard_devices.py "
            "or create %s",
            DEVICES_POOL_JSON,
        )
    else:
        logger.info("Loaded %s device(s) from pool + state", len(DEVICE_POOL))


def _run_precheck_or_abort(environment: Any) -> None:
    if not PRECHECK_ENABLED:
        logger.info("Pre-check disabled via PRECHECK_ENABLED=false")
        return

    bootstrap_url = f"{SETU_BASE_URL.rstrip('/')}/{SETU_BOOTSTRAP_PATH.lstrip('/')}"

    try:
        if USE_DEVICE_POOL:
            if not DEVICE_POOL:
                raise RuntimeError(
                    "Pre-check: USE_DEVICE_POOL=true but no devices loaded. "
                    f"Create {DEVICES_POOL_JSON} and run: python onboard_devices.py"
                )
            entry = DEVICE_POOL[0]
            vin = str(entry.get("vin", "")).strip()
            secret = str(entry.get("bootstrap_secret", "")).strip()
            if not vin or not secret:
                raise RuntimeError("Pre-check: first pool entry missing vin or bootstrap_secret")
        else:
            vin = PRECHECK_VIN
            secret = BOOTSTRAP_SECRET

        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "x-correlation-id": str(uuid.uuid4()),
        }
        if SETU_BOOTSTRAP_USE_AUTH and get_valid_tenant_token:
            headers["Authorization"] = f"Bearer {get_valid_tenant_token()}"
        elif SETU_BOOTSTRAP_USE_AUTH:
            auth_url = f"{AUTH_BASE_URL.rstrip('/')}/{SETU_AUTH_PATH.lstrip('/')}"
            auth_response = requests.post(
                auth_url,
                json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
                headers={"Content-Type": "application/json"},
                timeout=PRECHECK_TIMEOUT_SECONDS,
            )
            auth_response.raise_for_status()
            token = auth_response.json().get("access_token") or auth_response.json().get("token")
            if not token:
                raise RuntimeError("Auth response missing access token")
            headers["Authorization"] = f"Bearer {token}"

        bootstrap_response = requests.post(
            bootstrap_url,
            json={"vin": vin, "bootstrap_secret": secret},
            headers=headers,
            timeout=PRECHECK_TIMEOUT_SECONDS,
        )

        if bootstrap_response.status_code != 200:
            raise RuntimeError(
                "Dependency pre-check failed: bootstrap did not return 200. "
                f"status={bootstrap_response.status_code}, body={bootstrap_response.text}"
            )

        bootstrap_body = bootstrap_response.json()
        if not _response_has_required_fields(bootstrap_body):
            raise RuntimeError(
                "Dependency pre-check failed: bootstrap response missing required keys. "
                f"body={bootstrap_response.text}"
            )

        next_secret = _extract_next_bootstrap_secret(bootstrap_body)
        if USE_DEVICE_POOL and next_secret and DEVICE_POOL:
            with _POOL_LOCK:
                if str(DEVICE_POOL[0].get("vin", "")).strip() == vin:
                    DEVICE_POOL[0]["bootstrap_secret"] = next_secret

        logger.info("Pre-check passed for VIN=%s. Starting load phase.", vin)
    except Exception as exc:
        logger.error(
            "Dependency pre-check failed; aborting load before device spawn. %s",
            exc,
        )
        _set_process_exit_code(environment, 2)
        if environment.runner is not None:
            environment.runner.quit()


@events.init.add_listener
def configure_headless_defaults(environment: Any, **kwargs: Any) -> None:
    _load_device_pool()
    opts = getattr(environment, "parsed_options", None)
    if opts is not None:
        if not getattr(opts, "host", None):
            opts.host = SETU_BASE_URL
        if getattr(opts, "num_users", None) is None:
            opts.num_users = TOTAL_USERS
        if getattr(opts, "spawn_rate", None) is None:
            opts.spawn_rate = SPAWN_RATE


@events.test_start.add_listener
def precheck_on_test_start(environment: Any, **kwargs: Any) -> None:
    runner = environment.runner
    if isinstance(runner, (LocalRunner, MasterRunner)):
        _run_precheck_or_abort(environment)


@events.test_stop.add_listener
def validate_sla_and_persist_state(environment: Any, **kwargs: Any) -> None:
    runner = getattr(environment, "runner", None)
    persist_pool = USE_DEVICE_POOL and DEVICE_POOL and not isinstance(runner, WorkerRunner)
    if persist_pool:
        try:
            save_state_from_pool(_STATE_PATH, DEVICE_POOL)
            logger.info("Saved bootstrap secret state to %s", _STATE_PATH)
        except Exception as exc:
            logger.warning("Could not save device state file: %s", exc)

    stats = environment.stats.total
    requests_n = stats.num_requests
    failures = stats.num_failures

    if requests_n == 0:
        logger.error("No requests recorded. Marking test failed.")
        process_exit_code = 1
    else:
        error_rate_percent = (failures / requests_n) * 100.0
        p95_ms = stats.get_response_time_percentile(0.95)

        logger.info(
            "SLA check => p95=%.2f ms (target<%s), error_rate=%.2f%% (target<%s%%)",
            p95_ms,
            SLA_P95_MS,
            error_rate_percent,
            SLA_ERROR_RATE_PERCENT,
        )

        process_exit_code = 0
        if p95_ms > SLA_P95_MS:
            logger.error("SLA violation: p95 latency %.2f ms exceeds %s ms", p95_ms, SLA_P95_MS)
            process_exit_code = 1
        if error_rate_percent >= SLA_ERROR_RATE_PERCENT:
            logger.error(
                "SLA violation: error rate %.2f%% exceeds/equal target %s%%",
                error_rate_percent,
                SLA_ERROR_RATE_PERCENT,
            )
            process_exit_code = 1

    _set_process_exit_code(environment, process_exit_code)


def _assign_device_entry() -> dict[str, Any] | None:
    global _ASSIGN_SEQ
    if not DEVICE_POOL:
        return None
    with _ASSIGN_LOCK:
        idx = _ASSIGN_SEQ % len(DEVICE_POOL)
        _ASSIGN_SEQ += 1
        return DEVICE_POOL[idx]


class SetuBootstrapUser(HttpUser):
    host = SETU_BASE_URL
    wait_time = between(WAIT_MIN_SECONDS, WAIT_MAX_SECONDS)

    def on_start(self) -> None:
        self._device: dict[str, Any] | None = None
        if USE_DEVICE_POOL:
            self._device = _assign_device_entry()

    def _payload(self) -> dict[str, Any]:
        if USE_DEVICE_POOL and self._device:
            with _POOL_LOCK:
                vin = str(self._device.get("vin", "")).strip()
                secret = str(self._device.get("bootstrap_secret", "")).strip()
            return {"vin": vin, "bootstrap_secret": secret}
        return {
            "vin": generate_vin(),
            "bootstrap_secret": BOOTSTRAP_SECRET,
        }

    def _headers_for_request(self) -> dict[str, str]:
        if SETU_BOOTSTRAP_USE_AUTH:
            return self._headers_with_tenant_or_platform()
        return {
            "Content-Type": "application/json",
            "x-correlation-id": str(uuid.uuid4()),
        }

    def _headers_with_tenant_or_platform(self) -> dict[str, str]:
        if get_valid_tenant_token:
            return {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {get_valid_tenant_token()}",
                "x-correlation-id": str(uuid.uuid4()),
            }
        token = get_valid_token(self.client)
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "x-correlation-id": str(uuid.uuid4()),
        }

    @task
    def bootstrap(self) -> None:
        payload = self._payload()
        headers = self._headers_for_request()

        with self.client.post(
            SETU_BOOTSTRAP_PATH,
            json=payload,
            headers=headers,
            name="POST /api/v1/bootstrap",
            catch_response=True,
        ) as response:
            if response.status_code == 401:
                if SETU_BOOTSTRAP_USE_AUTH and invalidate_tenant_token:
                    invalidate_tenant_token()
                else:
                    invalidate_token()
                response.failure("Unauthorized - token invalid/expired")
                return

            if response.status_code != 200:
                response.failure(f"Unexpected status code: {response.status_code}")
                _log_failed_response(payload, response)
                return

            try:
                body = response.json()
            except json.JSONDecodeError:
                response.failure("Response is not valid JSON")
                _log_failed_response(payload, response)
                return

            if not _response_has_required_fields(body):
                response.failure("Required keys missing in bootstrap response")
                _log_failed_response(payload, response)
                return

            next_secret = _extract_next_bootstrap_secret(body)
            if USE_DEVICE_POOL and self._device and next_secret:
                vin = str(self._device.get("vin", "")).strip()
                with _POOL_LOCK:
                    for row in DEVICE_POOL:
                        if str(row.get("vin", "")).strip() == vin:
                            row["bootstrap_secret"] = next_secret
                            self._device["bootstrap_secret"] = next_secret
                            break

            response.success()


def _log_failed_response(payload: dict[str, Any], response: Any) -> None:
    logger.error(
        "Bootstrap failure | status=%s | request=%s | response=%s",
        response.status_code,
        payload,
        response.text,
    )
