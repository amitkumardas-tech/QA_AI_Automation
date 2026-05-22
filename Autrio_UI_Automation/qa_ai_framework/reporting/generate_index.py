"""Generate `artifacts/index.html` dashboard from existing report JSON files."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, List

from qa_ai_framework.config.settings import SETTINGS

LOGGER = logging.getLogger(__name__)

PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>AI QA Test Report</title>
    <style>
      body {{ font-family: Arial, sans-serif; margin: 0; padding: 24px; background: #f7f8fb; color: #1f2937; }}
      .container {{ max-width: 980px; margin: 0 auto; }}
      .card {{ background: #ffffff; border: 1px solid #e5e7eb; border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
      h1 {{ margin: 0 0 12px; }}
      .status {{ display: inline-block; font-weight: 700; padding: 6px 10px; border-radius: 999px; }}
      .status.pass {{ background: #dcfce7; color: #166534; }}
      .status.fail {{ background: #fee2e2; color: #991b1b; }}
      table {{ width: 100%; border-collapse: collapse; }}
      th, td {{ border: 1px solid #e5e7eb; padding: 8px; text-align: left; font-size: 14px; vertical-align: top; }}
      th {{ background: #f3f4f6; }}
      code {{ background: #f3f4f6; padding: 2px 4px; border-radius: 4px; }}
      .muted {{ color: #6b7280; font-size: 14px; }}
      .message {{ white-space: pre-wrap; word-break: break-word; }}
      select {{ padding: 6px 10px; border: 1px solid #d1d5db; border-radius: 8px; font-size: 14px; min-width: 360px; }}
      ul {{ margin: 4px 0; padding-left: 20px; }}
    </style>
  </head>
  <body>
    <div class="container">
      <h1>AI QA Automation Report Viewer</h1>
      <div class="card">
        <label for="reportSelect"><strong>Select report:</strong></label>
        <select id="reportSelect"></select>
        <p class="muted">
          Auto-generated from <code>qa_ai_framework/artifacts/reports/*.json</code>.
          Re-run <code>python -m qa_ai_framework.reporting.generate_index</code> to refresh.
        </p>
      </div>

      <div id="summary" class="card"></div>
      <div id="steps" class="card"></div>
      <div id="metadata" class="card"></div>
    </div>

    <script>
      const reports = {reports_json};

      const reportSelect = document.getElementById("reportSelect");
      const summaryEl = document.getElementById("summary");
      const stepsEl = document.getElementById("steps");
      const metadataEl = document.getElementById("metadata");

      const reportNames = Object.keys(reports).sort().reverse();
      reportNames.forEach((name) => {{
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        reportSelect.appendChild(option);
      }});

      function escapeHtml(value) {{
        if (value == null) return "";
        return String(value)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;");
      }}

      function renderValue(value) {{
        if (Array.isArray(value)) {{
          return `<ul>${{value
            .map((v) => `<li><code>${{escapeHtml(v)}}</code></li>`)
            .join("")}}</ul>`;
        }}
        if (value != null && typeof value === "object") {{
          return `<code>${{escapeHtml(JSON.stringify(value))}}</code>`;
        }}
        return `<code>${{escapeHtml(value ?? "")}}</code>`;
      }}

      function renderReport(reportName) {{
        const report = reports[reportName];
        const statusClass = report.status === "PASS" ? "pass" : "fail";

        summaryEl.innerHTML = `
          <h2>${{escapeHtml(report.test_name)}}</h2>
          <p><span class="status ${{statusClass}}">${{escapeHtml(report.status)}}</span></p>
          <p><strong>Timestamp:</strong> ${{escapeHtml(report.timestamp)}}</p>
          <p class="message"><strong>Message:</strong> ${{escapeHtml(report.message)}}</p>
        `;

        const steps = report.steps_executed || [];
        if (steps.length === 0) {{
          stepsEl.innerHTML = "<h3>Steps Executed</h3><p>No steps recorded.</p>";
        }} else {{
          const rows = steps
            .map(
              (step) => `
              <tr>
                <td>${{escapeHtml(step.action || "")}}</td>
                <td>${{escapeHtml(step.field || "")}}</td>
                <td><code>${{escapeHtml(step.selector || "")}}</code></td>
                <td>${{escapeHtml(step.value == null ? "" : step.value)}}</td>
                <td>${{escapeHtml(step.status || "")}}</td>
                <td>${{escapeHtml(step.message || "")}}</td>
              </tr>`
            )
            .join("");
          stepsEl.innerHTML = `
            <h3>Steps Executed</h3>
            <table>
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Field</th>
                  <th>Selector</th>
                  <th>Value</th>
                  <th>Status</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>${{rows}}</tbody>
            </table>
          `;
        }}

        const metadataRows = Object.entries(report.metadata || {{}})
          .map(
            ([key, value]) => `
            <tr>
              <td>${{escapeHtml(key)}}</td>
              <td>${{renderValue(value)}}</td>
            </tr>`
          )
          .join("");

        metadataEl.innerHTML = `
          <h3>Metadata</h3>
          <table>
            <thead><tr><th>Key</th><th>Value</th></tr></thead>
            <tbody>${{metadataRows}}</tbody>
          </table>
        `;
      }}

      reportSelect.addEventListener("change", (event) => {{
        renderReport(event.target.value);
      }});

      if (reportNames.length > 0) {{
        reportSelect.value = reportNames[0];
        renderReport(reportNames[0]);
      }}
    </script>
  </body>
</html>
"""


def load_reports(reports_dir: Path) -> Dict[str, Dict[str, Any]]:
    """Read every *.json under reports_dir into a dict keyed by filename."""
    reports: Dict[str, Dict[str, Any]] = {}
    files: List[Path] = sorted(reports_dir.glob("*.json"))
    for path in files:
        try:
            with path.open("r", encoding="utf-8") as report_file:
                reports[path.name] = json.load(report_file)
        except Exception as exc:  # pylint: disable=broad-except
            LOGGER.warning("Skipping unreadable report %s: %s", path, exc)
    return reports


def generate_index_html(reports_dir: Path, output_path: Path) -> Path:
    """Write a self-contained dashboard at output_path."""
    reports = load_reports(reports_dir)
    reports_json = json.dumps(reports, indent=2, ensure_ascii=False)
    html = PAGE_TEMPLATE.format(reports_json=reports_json)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    LOGGER.info(
        "Generated %s from %s report(s) in %s",
        output_path,
        len(reports),
        reports_dir,
    )
    return output_path


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Rebuild artifacts/index.html from existing JSON reports."
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=SETTINGS.reports_dir,
        help="Directory containing report JSON files.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=SETTINGS.artifacts_dir / "index.html",
        help="Path of the index.html file to write.",
    )
    args = parser.parse_args()
    generate_index_html(args.reports_dir.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
