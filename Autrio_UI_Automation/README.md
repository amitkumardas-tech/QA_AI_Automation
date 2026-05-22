# AI QA Automation Framework (VLM + Playwright)

Python framework for AI-assisted UI testing: launch Chromium, capture screenshots, map UI fields through a pluggable **Vision-Language Model (VLM)** layer, execute steps with **Playwright**, validate outcomes, and emit JSON reports.

## Requirements

- Python 3.10+
- Windows, macOS, or Linux (paths in examples use Windows-style where relevant)

## Quick start

From the repository root (`LoginPageTest`):

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Run the sample VWO login scenario:

```bash
python -m qa_ai_framework.main --test qa_ai_framework/tests/test_vwo_login.json
```

Run the Atrio DriveStream login scenario:

```bash
python -m qa_ai_framework.main --test qa_ai_framework/tests/test_atrio_login.json
```

Alternative (also works; adds the parent folder to `sys.path`):

```bash
python qa_ai_framework/main.py --test qa_ai_framework/tests/test_vwo_login.json
```

## Project layout

| Path | Purpose |
|------|---------|
| `qa_ai_framework/main.py` | CLI entry: loads JSON test, runs executor, prints summary |
| `qa_ai_framework/config/settings.py` | Environment-driven settings (timeouts, headless, retries) |
| `qa_ai_framework/vlm/vlm_client.py` | VLM abstraction; `vlm_identify_fields()` mocked for now |
| `qa_ai_framework/automation/browser.py` | Chromium launch, navigation, fill, click, screenshots |
| `qa_ai_framework/engine/executor.py` | Orchestrates VLM → actions → validation → report |
| `qa_ai_framework/validation/validator.py` | Text-based checks (e.g. substring on page body) |
| `qa_ai_framework/reporting/report.py` | JSON report model and file writer |
| `qa_ai_framework/tests/` | JSON test definitions |
| `qa_ai_framework/artifacts/` | Generated screenshots, reports, and optional HTML viewer |

## Execution pipeline

1. Launch Chromium (headless configurable).
2. Navigate to the test URL.
3. Capture a UI screenshot (before actions).
4. Call the VLM client to obtain a **field name → CSS selector** map (mock returns fixed selectors).
5. For each JSON step (`fill` / `click`), resolve the selector and run it via Playwright (first visible match when multiple nodes match).
6. Read page text and run validation rules.
7. Write a JSON report under `qa_ai_framework/artifacts/reports/`.
8. On failure, optionally capture a failure screenshot.

## Test case format (JSON)

Example (`qa_ai_framework/tests/test_vwo_login.json`):

```json
{
  "test_name": "VWO Login Test",
  "url": "https://app.vwo.com/#/login",
  "steps": [
    { "action": "fill", "field": "username", "value": "test_user" },
    { "action": "fill", "field": "password", "value": "wrong_password" },
    { "action": "click", "field": "login_button" }
  ],
  "validation": {
    "type": "text",
    "expected": "Invalid"
  }
}
```

- **Steps**: `action` is `fill` or `click`; `field` must match a key returned by the VLM layer.
- **Validation**: Currently supports `type: "text"` with `expected` as a case-insensitive substring check against the page body.

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `QA_HEADLESS` | `false` | Set to `true` to run Chromium headless |
| `QA_SLOW_MO_MS` | `0` | Playwright slow motion (ms) between actions |
| `QA_ACTION_TIMEOUT_MS` | `15000` | Default timeout for locators / actions |
| `QA_NAVIGATION_TIMEOUT_MS` | `30000` | Timeout for `page.goto` |
| `QA_MAX_RETRIES` | `1` | Retries per step on transient failures |
| `QA_SCREENSHOT_ON_FAILURE` | `true` | Capture screenshot when the run throws |

Example (PowerShell):

```powershell
$env:QA_HEADLESS="true"
$env:QA_NAVIGATION_TIMEOUT_MS="60000"
python -m qa_ai_framework.main --test qa_ai_framework/tests/test_vwo_login.json
```

## VLM layer

- **Mock**: `vlm_identify_fields(screenshot_path)` returns a fixed map (e.g. `username`, `password`, `login_button` → selectors). The screenshot path is validated so the pipeline stays realistic for a future API.
- **Pluggable**: Implement the same `identify_fields` contract (see `MockVLMClient` and `VLMClientProtocol` in `vlm_client.py`) and pass your client into `TestExecutor(vlm_client=...)`.

## Artifacts and reporting

- **Reports**: `qa_ai_framework/artifacts/reports/*.json` — includes `test_name`, `status`, `steps_executed`, `message`, `timestamp`, and `metadata` (paths to screenshots, test JSON path).
- **Screenshots**: `qa_ai_framework/artifacts/screenshots/`
- **HTML viewer**: `qa_ai_framework/artifacts/index.html` — open in a browser for a simple dashboard. If you add new report JSON files, refresh the embedded data in that file or open the raw JSON under `reports/`.

## Extensibility notes

- **Multiple tests**: Add more JSON files under `qa_ai_framework/tests/` and point `--test` at each file (or wrap in a small runner / CI matrix).
- **Parallel runs**: Instantiate separate `TestExecutor` + `BrowserManager` per worker; avoid sharing one browser across processes.
- **Real VLM**: Replace mock mapping with an HTTP call to your model; keep returning the same `Dict[str, str]` shape.

## Troubleshooting

- **`ModuleNotFoundError: qa_ai_framework`**: Run from repo root using `python -m qa_ai_framework.main ...`.
- **`playwright` not found**: `python -m pip install playwright` then `python -m playwright install chromium`.
- **Navigation timeout**: Increase `QA_NAVIGATION_TIMEOUT_MS` or check network / VPN.
- **Validation FAIL**: The live site copy may not contain the substring in `validation.expected`; adjust the JSON or extend `Validator` for richer checks.

## License

Use and modify according to your organization’s policies; no license file is bundled unless you add one.
