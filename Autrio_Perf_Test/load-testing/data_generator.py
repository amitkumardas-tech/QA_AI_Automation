"""Synthetic VIN generation for onboarding and non-pool load tests."""

from __future__ import annotations

import random
import string
import time


def generate_vin() -> str:
    """Generate a unique VIN-like identifier (17 chars), avoiding I/O/Q."""
    allowed = "ABCDEFGHJKLMNPRSTUVWXYZ" + string.digits
    epoch_part = format(int(time.time() * 1000), "x").upper()
    random_part = "".join(random.choice(allowed) for _ in range(17))
    vin = (epoch_part + random_part)[:17]
    return vin
