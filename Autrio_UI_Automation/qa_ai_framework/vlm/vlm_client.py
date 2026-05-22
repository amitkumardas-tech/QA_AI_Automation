"""VLM client abstraction with mock field identification."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Protocol

LOGGER = logging.getLogger(__name__)

# Field registry: maps logical field names (from JSON steps) to Playwright selectors.
# Mock VLM returns entries for requested fields only (simulates per-step vision detection).
FIELD_SELECTOR_REGISTRY: Dict[str, str] = {
    "username": (
        "input[name='username'], "
        "input[name='email'], "
        "input[type='email'], "
        "input[autocomplete='username'], "
        "input[id*='email' i], "
        "input[placeholder*='email' i], "
        "input[placeholder*='company' i]"
    ),
    "password": (
        "input[name='password'], "
        "input[type='password'], "
        "input[autocomplete='current-password'], "
        "input[id*='password' i], "
        "input[placeholder*='password' i]"
    ),
    "login_button": (
        "button[type='submit'], "
        "button:has-text('Sign in'), "
        "button:has-text('Login'), "
        "input[type='submit']"
    ),
    "tab_organization": (
        "button:has-text('Organization'), " "[role='tab']:has-text('Organization')"
    ),
    "nav_overview": (
        "[href$='/organization']:has-text('Overview'), "
        "[href*='dashboard']:has-text('Overview'), "
        "a:has-text('Overview')"
    ),
    "nav_product_variants": (
        "[href*='product-variants'], " "a:has-text('Product variants')"
    ),
    "nav_devices": ("[href$='/organization/devices'], " "a:has-text('Devices')"),
    "nav_release_feed": (
        "[href*='configuration-release-feed'], "
        "a:has-text('Release feed'), "
        "a:has-text('Release Feed')"
    ),
}

DEFAULT_LOGIN_FIELDS = ("username", "password", "login_button")


class VLMClientProtocol(Protocol):
    """Protocol for pluggable VLM implementations."""

    def identify_fields(
        self,
        screenshot_path: Path,
        fields: Optional[List[str]] = None,
    ) -> Dict[str, str]:
        """Return a field-name to selector mapping for the given screenshot."""


class MockVLMClient:
    """Mock VLM: uses screenshot path + requested field names to resolve selectors."""

    def identify_fields(
        self,
        screenshot_path: Path,
        fields: Optional[List[str]] = None,
    ) -> Dict[str, str]:
        LOGGER.info("VLM processing screenshot: %s fields=%s", screenshot_path, fields)
        return vlm_identify_fields(screenshot_path, fields=fields)


def vlm_identify_fields(
    screenshot_path: Path,
    fields: Optional[List[str]] = None,
) -> Dict[str, str]:
    """
    Identify UI fields from a screenshot (mocked).

    Per-step flow: executor passes the target field for the upcoming action;
    mock returns the matching selector from FIELD_SELECTOR_REGISTRY.
    """
    if not screenshot_path.exists():
        raise FileNotFoundError(f"Screenshot not found: {screenshot_path}")

    requested = list(fields) if fields else list(DEFAULT_LOGIN_FIELDS)
    LOGGER.info(
        "Mock VLM identified fields from %s (requested: %s)",
        screenshot_path,
        requested,
    )

    result: Dict[str, str] = {}
    for field_name in requested:
        selector = FIELD_SELECTOR_REGISTRY.get(field_name)
        if selector:
            result[field_name] = selector
        else:
            LOGGER.warning("Mock VLM has no selector for field '%s'", field_name)

    return result
