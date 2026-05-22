"""Execution engine that orchestrates VLM + Playwright test flow."""

from __future__ import annotations

import json
import logging
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from qa_ai_framework.automation.browser import BrowserManager
from qa_ai_framework.config.settings import SETTINGS
from qa_ai_framework.reporting.report import TestReport, save_report
from qa_ai_framework.validation.validator import ValidationResult, Validator
from qa_ai_framework.vlm.vlm_client import MockVLMClient, VLMClientProtocol

LOGGER = logging.getLogger(__name__)
ORG_LOGIN_PREAMBLE_FIELDS = ["tab_organization", "username", "password", "login_button"]


@dataclass
class ActionResult:
    """Execution detail for a single step."""

    action: str
    field: str
    selector: str
    value: Optional[str]
    status: str
    message: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "field": self.field,
            "selector": self.selector,
            "value": self.value,
            "status": self.status,
            "message": self.message,
        }


class TestExecutor:
    """Run a JSON-driven UI test using browser + VLM + validator."""

    def __init__(self, vlm_client: Optional[VLMClientProtocol] = None) -> None:
        self.vlm_client = vlm_client or MockVLMClient()
        self.validator = Validator()
        self.browser = BrowserManager()

    def run_test(
        self,
        test_path: Path,
        keep_browser_open: bool = False,
        reset_session: bool = False,
    ) -> TestReport:
        SETTINGS.ensure_directories()
        test_data = self._load_test_case(test_path)
        return self._run_test_case(
            test_path=test_path,
            test_data=test_data,
            keep_browser_open=keep_browser_open,
            reset_session=reset_session,
        )

    def _run_test_case(
        self,
        test_path: Path,
        test_data: Dict[str, Any],
        keep_browser_open: bool = False,
        reset_session: bool = False,
    ) -> TestReport:
        test_name = test_data.get("test_name", "Unnamed Test")

        LOGGER.info("Starting test: %s", test_name)
        steps_executed: List[Dict[str, Any]] = []
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_name_slug = self._artifact_safe_name(test_name)
        step_screenshots: List[str] = []

        try:
            if self.browser.page is None:
                self.browser.launch()
            elif reset_session:
                self.browser.reset_context()
            self.browser.navigate(test_data["url"])

            steps_executed.extend(
                self._execute_steps(
                    test_data.get("steps", []),
                    test_name_slug=test_name_slug,
                    run_id=run_id,
                    step_screenshots=step_screenshots,
                )
            )

            page_text = self.browser.get_page_text()
            current_url = self.browser.get_current_url()

            if "validations" in test_data and isinstance(
                test_data["validations"], list
            ):
                validation: ValidationResult = self.validator.validate_many(
                    page_text=page_text,
                    rules=test_data["validations"],
                    current_url=current_url,
                )
            else:
                validation = self.validator.validate(
                    page_text=page_text,
                    validation_rule=test_data.get("validation", {}),
                    current_url=current_url,
                )

            report = TestReport(
                test_name=test_name,
                status=validation.status,
                steps_executed=steps_executed,
                message=validation.message,
                metadata={
                    "test_case_path": str(test_path),
                    "step_screenshots": step_screenshots,
                },
            )
        except Exception as exc:  # pylint: disable=broad-except
            LOGGER.exception("Test execution failed: %s", exc)
            failure_shot = None
            if SETTINGS.screenshot_on_failure:
                try:
                    failure_name = f"{test_name_slug}_{run_id}_failure.png"
                    failure_shot = self.browser.take_screenshot(
                        SETTINGS.screenshots_dir / failure_name
                    )
                except Exception:  # pylint: disable=broad-except
                    LOGGER.exception("Failed to capture failure screenshot.")

            report = TestReport(
                test_name=test_name,
                status="FAIL",
                steps_executed=steps_executed,
                message=str(exc),
                metadata={
                    "test_case_path": str(test_path),
                    "failure_screenshot": str(failure_shot) if failure_shot else None,
                },
            )
        finally:
            if not keep_browser_open:
                self.browser.close()

        report_path = SETTINGS.reports_dir / f"{test_name_slug}_{run_id}.json"
        save_report(report, report_path)
        LOGGER.info("Report generated: %s", report_path)
        return report

    def run_suite(self, test_paths: List[Path]) -> List[TestReport]:
        """
        Run multiple tests in a single browser session.

        This avoids reopening Chromium for each test file.
        """
        if not test_paths:
            return []

        reports: List[TestReport] = []
        org_session_established = False
        try:
            self.browser.launch()
            for test_path in test_paths:
                loaded_test = self._load_test_case(test_path)
                has_org_login_preamble = self._has_org_login_preamble(
                    loaded_test.get("steps", [])
                )
                if org_session_established and has_org_login_preamble:
                    loaded_test = self._strip_org_login_preamble(loaded_test)

                reports.append(
                    self._run_test_case(
                        test_path=test_path,
                        test_data=loaded_test,
                        keep_browser_open=True,
                        reset_session=False,
                    )
                )
                if has_org_login_preamble and reports[-1].status == "PASS":
                    org_session_established = True
        finally:
            self.browser.close()
        return reports

    @staticmethod
    def _artifact_safe_name(name: str) -> str:
        """Replace unsafe filename characters without altering directory paths."""
        cleaned = "".join(
            char if char.isalnum() or char in ("-", "_") else "_"
            for char in name.strip()
        )
        return cleaned or "unnamed_test"

    @staticmethod
    def _load_test_case(test_path: Path) -> Dict[str, Any]:
        with test_path.open("r", encoding="utf-8") as test_file:
            return json.load(test_file)

    @staticmethod
    def _has_org_login_preamble(steps: List[Dict[str, Any]]) -> bool:
        if len(steps) < len(ORG_LOGIN_PREAMBLE_FIELDS):
            return False
        first_fields = [str(step.get("field", "")) for step in steps[:4]]
        return first_fields == ORG_LOGIN_PREAMBLE_FIELDS

    @staticmethod
    def _strip_org_login_preamble(test_data: Dict[str, Any]) -> Dict[str, Any]:
        trimmed = deepcopy(test_data)
        steps = list(trimmed.get("steps", []))
        trimmed["steps"] = steps[4:]
        return trimmed

    def _execute_steps(
        self,
        steps: List[Dict[str, Any]],
        test_name_slug: str,
        run_id: str,
        step_screenshots: List[str],
    ) -> List[Dict[str, Any]]:
        executed: List[Dict[str, Any]] = []
        for step_index, step in enumerate(steps, start=1):
            action = step.get("action")
            field = step.get("field")
            value = step.get("value")

            if not field:
                raise ValueError(f"Step {step_index} is missing required 'field'.")

            screenshot_path = self.browser.take_screenshot(
                SETTINGS.screenshots_dir
                / f"{test_name_slug}_{run_id}_step_{step_index}_{field}.png"
            )
            step_screenshots.append(str(screenshot_path))

            selector_map = self.vlm_client.identify_fields(
                screenshot_path,
                fields=[field],
            )
            LOGGER.info(
                "VLM selector map for step %s field '%s': %s",
                step_index,
                field,
                selector_map,
            )
            selector = selector_map.get(field, "")

            if not selector:
                raise ValueError(
                    f"VLM did not return selector for field '{field}' (step {step_index})."
                )

            action_result = self._execute_with_retry(action, field, selector, value)
            executed.append(action_result.as_dict())

            if action_result.status == "FAIL":
                raise RuntimeError(action_result.message)

        return executed

    def _execute_with_retry(
        self,
        action: Optional[str],
        field: Optional[str],
        selector: str,
        value: Optional[str],
    ) -> ActionResult:
        action_name = (action or "").strip().lower()
        field_name = field or ""
        retries = max(1, SETTINGS.max_retries)
        last_error: Optional[Exception] = None

        for attempt in range(1, retries + 1):
            try:
                LOGGER.info(
                    "Executing action=%s field=%s selector=%s attempt=%s",
                    action_name,
                    field_name,
                    selector,
                    attempt,
                )
                if action_name == "fill":
                    self.browser.fill(selector, value or "")
                elif action_name == "click":
                    self.browser.click(selector)
                else:
                    raise ValueError(f"Unsupported action '{action_name}'.")

                return ActionResult(
                    action=action_name,
                    field=field_name,
                    selector=selector,
                    value=value,
                    status="PASS",
                    message=f"Action '{action_name}' executed successfully.",
                )
            except Exception as exc:  # pylint: disable=broad-except
                last_error = exc
                LOGGER.warning(
                    "Action failed on attempt %s/%s: %s", attempt, retries, exc
                )

        return ActionResult(
            action=action_name,
            field=field_name,
            selector=selector,
            value=value,
            status="FAIL",
            message=f"Action '{action_name}' failed after {retries} attempt(s): {last_error}",
        )
