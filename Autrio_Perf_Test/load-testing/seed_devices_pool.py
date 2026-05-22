#!/usr/bin/env python3
"""
Write devices_pool.json + device_bootstrap_state.json from env when Abhilekh provision API is unknown.

Required: MANUAL_VIN, MANUAL_BOOTSTRAP_SECRET
Optional: MANUAL_DEVICE_ID

Uses same DEVICES_POOL_JSON / DEVICE_SECRETS_STATE_JSON as config (load .env via importing config).
"""

from __future__ import annotations

import sys

from paths import ensure_root_on_path, resolve_data_path

ensure_root_on_path()

from config import (  # noqa: E402
    DEVICE_SECRETS_STATE_JSON,
    DEVICES_POOL_JSON,
    MANUAL_BOOTSTRAP_SECRET,
    MANUAL_DEVICE_ID,
    MANUAL_VIN,
)
from device_pool import write_pool_and_state  # noqa: E402


def main() -> None:
    if not MANUAL_VIN or not MANUAL_BOOTSTRAP_SECRET:
        print("Set MANUAL_VIN and MANUAL_BOOTSTRAP_SECRET in the environment.", file=sys.stderr)
        sys.exit(1)

    row: dict[str, str] = {"vin": MANUAL_VIN, "bootstrap_secret": MANUAL_BOOTSTRAP_SECRET}
    if MANUAL_DEVICE_ID:
        row["device_id"] = MANUAL_DEVICE_ID
    pool = [row]

    pool_path = resolve_data_path(DEVICES_POOL_JSON)
    state_path = resolve_data_path(DEVICE_SECRETS_STATE_JSON)
    write_pool_and_state(pool_path, state_path, pool)
    print(f"Wrote {pool_path}")
    print(f"Wrote {state_path}")


if __name__ == "__main__":
    main()
