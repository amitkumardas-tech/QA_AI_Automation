"""Framework configuration settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    """Parse boolean env vars with common truthy/falsey values."""
    raw = os.getenv(name)
    if raw is None:
        return default

    value = raw.strip().lower()
    if value in {"1", "true", "yes", "y", "on"}:
        return True
    if value in {"0", "false", "no", "n", "off"}:
        return False
    return default


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment with safe defaults."""

    base_dir: Path = Path(__file__).resolve().parents[1]
    artifacts_dir: Path = base_dir / "artifacts"
    reports_dir: Path = artifacts_dir / "reports"
    screenshots_dir: Path = artifacts_dir / "screenshots"
    # Default to headed mode so the browser window is visible during runs.
    headless: bool = _env_bool("QA_HEADLESS", False)
    slow_mo_ms: int = int(os.getenv("QA_SLOW_MO_MS", "0"))
    action_timeout_ms: int = int(os.getenv("QA_ACTION_TIMEOUT_MS", "15000"))
    navigation_timeout_ms: int = int(os.getenv("QA_NAVIGATION_TIMEOUT_MS", "30000"))
    max_retries: int = int(os.getenv("QA_MAX_RETRIES", "1"))
    screenshot_on_failure: bool = _env_bool("QA_SCREENSHOT_ON_FAILURE", True)

    def ensure_directories(self) -> None:
        """Create report and screenshot directories if missing."""
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)


SETTINGS = Settings()
