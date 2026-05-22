"""Validation helpers for executed UI tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional


@dataclass(frozen=True)
class ValidationResult:
    """Structured validation output."""

    status: str
    message: str


class Validator:
    """Validates page outcome using simple strategy definitions."""

    def validate(
        self,
        page_text: str,
        validation_rule: Dict[str, Any],
        current_url: str = "",
    ) -> ValidationResult:
        """Run a single validation rule. Supports types: 'text', 'url_contains'."""
        validation_type = (validation_rule.get("type") or "").strip().lower()
        expected = validation_rule.get("expected", "")

        if validation_type == "text":
            return self._validate_text(page_text, expected)
        if validation_type == "url_contains":
            return self._validate_url_contains(current_url, expected)

        return ValidationResult(
            status="FAIL",
            message=f"Unsupported validation type: '{validation_type}'.",
        )

    def validate_many(
        self,
        page_text: str,
        rules: Iterable[Dict[str, Any]],
        current_url: str = "",
    ) -> ValidationResult:
        """Run several rules; PASS only if all pass."""
        rules_list = list(rules)
        if not rules_list:
            return ValidationResult(
                status="FAIL",
                message="No validation rules provided.",
            )

        failures: List[str] = []
        passes: List[str] = []
        for rule in rules_list:
            result = self.validate(page_text, rule, current_url=current_url)
            if result.status == "PASS":
                passes.append(result.message)
            else:
                failures.append(result.message)

        if failures:
            return ValidationResult(
                status="FAIL",
                message=f"{len(failures)} of {len(rules_list)} assertions failed: "
                + " | ".join(failures),
            )
        return ValidationResult(
            status="PASS",
            message=f"All {len(rules_list)} assertions passed: " + " | ".join(passes),
        )

    @staticmethod
    def _validate_text(page_text: str, expected: Any) -> ValidationResult:
        if isinstance(expected, list):
            missing = [
                term for term in expected if str(term).lower() not in page_text.lower()
            ]
            if missing:
                return ValidationResult(
                    status="FAIL",
                    message=f"Expected text(s) not found on page: {missing}",
                )
            return ValidationResult(
                status="PASS",
                message=f"Expected text(s) found on page: {expected}",
            )

        if str(expected).lower() in page_text.lower():
            return ValidationResult(
                status="PASS",
                message=f"Expected text '{expected}' found on page.",
            )
        return ValidationResult(
            status="FAIL",
            message=f"Expected text '{expected}' not found on page.",
        )

    @staticmethod
    def _validate_url_contains(current_url: str, expected: Any) -> ValidationResult:
        if not current_url:
            return ValidationResult(
                status="FAIL",
                message="No current URL captured for url_contains validation.",
            )
        if str(expected).lower() in current_url.lower():
            return ValidationResult(
                status="PASS",
                message=f"URL contains expected fragment '{expected}'.",
            )
        return ValidationResult(
            status="FAIL",
            message=f"URL '{current_url}' does not contain expected '{expected}'.",
        )
