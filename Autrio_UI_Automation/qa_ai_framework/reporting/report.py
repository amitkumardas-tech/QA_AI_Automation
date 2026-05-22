"""Report model and persistence utilities."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class TestReport:
    """Final structured report for a single test execution."""

    test_name: str
    status: str
    steps_executed: List[Dict[str, Any]] = field(default_factory=list)
    message: str = ""
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def save_report(report: TestReport, output_path: Path) -> Path:
    """Write report JSON to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as report_file:
        json.dump(report.to_dict(), report_file, indent=2)
    return output_path
