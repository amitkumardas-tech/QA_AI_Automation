"""Browser automation primitives built on Playwright."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    sync_playwright,
)

from qa_ai_framework.config.settings import SETTINGS

LOGGER = logging.getLogger(__name__)


class BrowserManager:
    """Lifecycle manager for Playwright Chromium browser and page."""

    def __init__(self) -> None:
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    def launch(self) -> Page:
        LOGGER.info("Launching Chromium (headless=%s)", SETTINGS.headless)
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=SETTINGS.headless,
            slow_mo=SETTINGS.slow_mo_ms,
        )
        self._context = self._browser.new_context()
        self.page = self._context.new_page()
        self.page.set_default_timeout(SETTINGS.action_timeout_ms)
        return self.page

    def navigate(self, url: str) -> None:
        if not self.page:
            raise RuntimeError("Browser not launched before navigation.")
        LOGGER.info("Navigating to URL: %s", url)
        self.page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=SETTINGS.navigation_timeout_ms,
        )

    def reset_context(self) -> None:
        """
        Reset browser context/page while keeping the same browser process.

        Useful for suite execution so each test starts with a clean session
        (cookies/local storage) without reopening Chromium.
        """
        if not self._browser:
            raise RuntimeError("Browser not launched before resetting context.")
        if self._context:
            self._context.close()
        self._context = self._browser.new_context()
        self.page = self._context.new_page()
        self.page.set_default_timeout(SETTINGS.action_timeout_ms)

    def take_screenshot(self, output_path: Path, full_page: bool = True) -> Path:
        if not self.page:
            raise RuntimeError("Browser not launched before screenshot.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        LOGGER.info("Capturing screenshot: %s", output_path)
        self.page.screenshot(path=str(output_path), full_page=full_page)
        return output_path

    def fill(self, selector: str, value: str) -> None:
        if not self.page:
            raise RuntimeError("Browser not launched before fill action.")
        LOGGER.info("Filling selector %s", selector)
        locator = self.page.locator(selector).first
        locator.wait_for(state="visible", timeout=SETTINGS.action_timeout_ms)
        locator.fill(value)

    def click(self, selector: str) -> None:
        if not self.page:
            raise RuntimeError("Browser not launched before click action.")
        LOGGER.info("Clicking selector %s", selector)
        locator = self.page.locator(selector).first
        locator.wait_for(state="visible", timeout=SETTINGS.action_timeout_ms)
        locator.click()
        for state in ("domcontentloaded", "networkidle"):
            try:
                self.page.wait_for_load_state(state, timeout=SETTINGS.action_timeout_ms)
            except Exception:  # pylint: disable=broad-except
                LOGGER.debug(
                    "wait_for_load_state(%s) timed out after click on %s",
                    state,
                    selector,
                )
        self.page.wait_for_timeout(800)

    def get_page_text(self) -> str:
        if not self.page:
            raise RuntimeError("Browser not launched before read action.")
        text = self.page.inner_text("body")
        return text or ""

    def get_current_url(self) -> str:
        if not self.page:
            return ""
        return self.page.url or ""

    def close(self) -> None:
        LOGGER.info("Closing browser resources")
        if self._context:
            self._context.close()
        if self._browser:
            self._browser.close()
        if self._playwright:
            self._playwright.stop()
