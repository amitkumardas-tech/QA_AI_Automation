"""Load device VIN/secret pool and merge persisted rotation state."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from typing import Any


def load_json_list(path: str) -> list[dict[str, Any]]:
    if not path or not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, list):
        return list(data)
    if isinstance(data, dict) and "devices" in data:
        return list(data["devices"])
    return []


def load_state_by_vin(state_path: str) -> dict[str, str]:
    """Return map vin -> latest bootstrap_secret from state file."""
    if not state_path or not os.path.isfile(state_path):
        return {}
    with open(state_path, encoding="utf-8") as handle:
        raw = json.load(handle)
    out: dict[str, str] = {}
    if isinstance(raw, dict):
        if "devices" in raw and isinstance(raw["devices"], list):
            for item in raw["devices"]:
                if isinstance(item, dict):
                    vin = str(item.get("vin", "")).strip()
                    secret = item.get("bootstrap_secret")
                    if vin and isinstance(secret, str) and secret.strip():
                        out[vin] = secret.strip()
        elif "by_vin" in raw and isinstance(raw["by_vin"], dict):
            for vin, secret in raw["by_vin"].items():
                if secret:
                    out[str(vin)] = str(secret).strip()
    return out


def merge_pool_with_state(pool_path: str, state_path: str) -> list[dict[str, Any]]:
    pool = load_json_list(pool_path)
    if not pool:
        return []
    state_map = load_state_by_vin(state_path)
    merged: list[dict[str, Any]] = []
    for row in pool:
        row_copy = deepcopy(row)
        vin = str(row_copy.get("vin", "")).strip()
        if vin and vin in state_map:
            row_copy["bootstrap_secret"] = state_map[vin]
        merged.append(row_copy)
    return merged


def save_state_from_pool(state_path: str, pool: list[dict[str, Any]]) -> None:
    """Persist current bootstrap_secret per VIN for the next perf run."""
    devices = []
    for row in pool:
        vin = str(row.get("vin", "")).strip()
        secret = row.get("bootstrap_secret")
        device_id = row.get("device_id")
        entry: dict[str, Any] = {"vin": vin, "bootstrap_secret": secret}
        if device_id:
            entry["device_id"] = device_id
        if vin and isinstance(secret, str) and secret.strip():
            devices.append(entry)
    payload = {"version": 1, "devices": devices}
    directory = os.path.dirname(os.path.abspath(state_path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(state_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def write_pool_and_state(pool_path: str, state_path: str, pool: list[dict[str, Any]]) -> None:
    """Write devices_pool.json and the matching bootstrap secret state file."""
    with open(pool_path, "w", encoding="utf-8") as handle:
        json.dump(pool, handle, indent=2)
    save_state_from_pool(state_path, pool)
