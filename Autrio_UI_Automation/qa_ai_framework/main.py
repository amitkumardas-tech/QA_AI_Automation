"""Entry point for AI QA automation framework."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sys

if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[1]))

from qa_ai_framework.engine.executor import TestExecutor

ATRIO_SUITE_ORDER = [
    "test_atrio_login.json",
    "test_atrio_home_overview.json",
    "test_atrio_fleet_product_variants.json",
    "test_atrio_fleet_devices.json",
    "test_atrio_fleet_release_feed.json",
]


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run AI QA automation test using Playwright + VLM abstraction."
    )
    parser.add_argument(
        "--test",
        type=str,
        default="qa_ai_framework/tests/test_vwo_login.json",
        help="Path to JSON test case file.",
    )
    parser.add_argument(
        "--suite",
        type=str,
        choices=["atrio"],
        help="Run a predefined suite in one browser session.",
    )
    return parser.parse_args()


def main() -> None:
    configure_logging()
    args = parse_args()

    executor = TestExecutor()
    if args.suite == "atrio":
        tests_dir = Path("qa_ai_framework/tests")
        suite_paths = [tests_dir / filename for filename in ATRIO_SUITE_ORDER]
        reports = executor.run_suite([path.resolve() for path in suite_paths])
        for report in reports:
            print(f"Test: {report.test_name}")
            print(f"Status: {report.status}")
            print(f"Message: {report.message}")
    else:
        test_file = Path(args.test).resolve()
        report = executor.run_test(test_file)
        print(f"Test: {report.test_name}")
        print(f"Status: {report.status}")
        print(f"Message: {report.message}")

    print("Artifacts generated under qa_ai_framework/artifacts/")


if __name__ == "__main__":
    main()
