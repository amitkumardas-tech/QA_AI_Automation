# Setu Bootstrap Load Testing Framework

Production-ready Locust framework for performance testing Setu Device Bootstrap API.

## Run Checklist

1. Start Setu with local downstream URLs: `PARICHAY_BASE_URL=http://localhost:8000`, `ABHILEKH_BASE_URL=http://localhost:8003`, `KAVACH_BASE_URL=http://localhost:8005`.
2. Set `load-testing/.env` values: `SETU_BASE_URL=http://localhost:8002`, `AUTH_BASE_URL=http://localhost:8000`, `PRECHECK_ENABLED=true`, and either matching `PRECHECK_VIN` + `SETU_BOOTSTRAP_SECRET` (legacy mode) or `USE_DEVICE_POOL=true` with `devices_pool.json` from onboarding (see below).
3. Ensure VIN/secret match Setu test fixtures: `setu/tests/config.yaml` (`verify_inputs.bootstrap.vin`) and `setu/tests/secrets.yaml` (`secrets[vin]`).
4. Run one manual bootstrap sanity POST to `http://localhost:8002/api/v1/bootstrap`; continue only if status is `200`.
5. Run Locust headless (`10 devices`, `1 device/s`, `1m`) and review `reports/` CSV, `reports/index.html`, and SLA exit code.

## Scope

- Target endpoint: `POST /api/v1/bootstrap`
- Optional platform auth: `POST /api/v1/auth/platform-login` (when `SETU_BOOTSTRAP_USE_AUTH=true` and tenant token is unavailable)
- Load goal (default): 10 devices, spawn rate 1 device/sec, run time 1 minute
- Validation:
  - HTTP status must be `200`
  - Response must contain either:
    - `device_token` and `mqtt_config`, or
    - Setu shape (`access_token` + MQTT/enrichment fields)
- SLA gate (defaults):
  - P95 latency `< 300ms`
  - Error rate `< 1%`

## Project Structure

```text
load-testing/
├── locustfile.py
├── config.py
├── auth.py
├── tenant_auth.py
├── device_pool.py
├── onboard_devices.py
├── seed_devices_pool.py
├── data_generator.py
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
├── run.sh
├── .env.example
├── devices_pool.example.json
└── README.md
```

## Prerequisites

- Python 3.10+
- Docker (for container/distributed mode)
- Reachable Setu service

## Configuration

1. Copy env file (from project root):

```bash
cp load-testing/.env.example load-testing/.env
```

PowerShell (Windows):

```powershell
Copy-Item .\load-testing\.env.example .\load-testing\.env
```

If you are already inside `load-testing/`, use:

```bash
cp .env.example .env
```

```powershell
Copy-Item .env.example .env
```

2. Update `load-testing/.env` values for your environment.

Important variables:

- `SETU_BASE_URL` (default `http://localhost:8002`)
- `SETU_BOOTSTRAP_PATH` (default `/api/v1/bootstrap`)
- `AUTH_BASE_URL` (default `http://localhost:8000`, alias: `PARICHAY_BASE`)
- `SETU_AUTH_PATH` (default `/api/v1/auth/platform-login`)
- `SETU_ADMIN_EMAIL`
- `SETU_ADMIN_PASSWORD`
- `SETU_BOOTSTRAP_SECRET`
- `LOCUST_USERS`, `LOCUST_SPAWN_RATE`, `LOCUST_RUN_TIME`
- `SLA_P95_MS`, `SLA_ERROR_RATE_PERCENT`
- `PRECHECK_ENABLED`, `PRECHECK_VIN`, `PRECHECK_TIMEOUT_SECONDS`
- `USE_DEVICE_POOL`, `DEVICES_POOL_JSON`, `DEVICE_SECRETS_STATE_JSON`, `SETU_BOOTSTRAP_USE_AUTH`
- Tenant onboarding (for `onboard_devices.py`): `TENANT_AUTH_PATH`, `TENANT_LOGIN_EMAIL` (alias: `TENANT_EMAIL`), `TENANT_LOGIN_PASSWORD` (alias: `TENANT_PASSWORD`), `TENANT_ID`, `ABHILEKH_API_BASE` (alias: `ABHILEKH_BASE`), `VARIANT_ID`, `ACTIVE_RELEASE_ID` (alias: `RELEASE_ID`), `DEVICE_STATUS_TYPE`, `DEVICE_METADATA_JSON`, `DEVICE_BOOTSTRAP_PROVISION_REASON`, `ONBOARD_DEVICE_COUNT` (alias: `N`)
- Onboarding behavior controls: `ABHILEKH_DEVICE_BOOTSTRAP_PATH_TEMPLATES`, `ONBOARD_BIND_BEFORE_BOOTSTRAP`, `ONBOARD_BIND_RELEASE_OPTIONAL`

## Usage Matrix (Local / Docker / CI)

| Mode | Use Case | Command |
|---|---|---|
| Local (quick) | Developer run from laptop | `pip install -r requirements.txt && bash run.sh` |
| Local (custom) | Override devices/rate/runtime | `SETU_BASE_URL=http://localhost:8002 LOCUST_USERS=10 LOCUST_SPAWN_RATE=1 LOCUST_RUN_TIME=1m bash run.sh` |
| Local (UI mode) | Debug requests in web UI | `locust -f locustfile.py --host http://localhost:8002` then open `http://localhost:8089` |
| Docker single-node | Reproducible containerized run | `docker compose up --build locust-master` |
| Docker distributed | Higher concurrency with workers | `docker compose up --build --scale locust-worker=2` |
| CI headless | Pipeline load gate | `pip install -r requirements.txt && locust -f locustfile.py --headless -u 10 -r 1 --run-time 1m --host "$SETU_BASE_URL" --csv reports/setu --csv-full-history --html reports/index.html` |

## Local Run (Recommended)

```bash
pip install -r requirements.txt
bash run.sh
```

Outputs (CSV):

- `reports/setu_stats.csv`
- `reports/setu_failures.csv`
- `reports/setu_stats_history.csv`
- `reports/index.html` (Locust HTML report)

The run exits with non-zero code when SLA check fails.

## Local Run (Windows PowerShell)

```powershell
cd .\load-testing
.\.venv\Scripts\python -m locust -f locustfile.py --headless -u 10 -r 1 --run-time 1m --host http://localhost:8002 --csv reports/setu --csv-full-history --html reports/index.html
```

## Docker Distributed Run

```bash
docker compose up --build --scale locust-worker=2
```

Notes:

- Master UI is exposed on `http://localhost:8089` (if running non-headless mode).
- Current compose uses headless execution in `locust-master` command.
- `./reports` on the host is mounted to `/load-testing/reports` so CSV and `index.html` persist after the run.
- For `USE_DEVICE_POOL=true`, bind-mount `devices_pool.json` (and optionally `device_bootstrap_state.json`) into the container working directory, or bake them into the image, so workers and master read the same pool file.
- Scale workers as needed:
  - `--scale locust-worker=3`
  - `--scale locust-worker=5`

## CI Integration Example

Use this as a pipeline step:

```bash
pip install -r requirements.txt
mkdir -p reports
locust -f locustfile.py \
  --headless \
  -u "${LOCUST_USERS:-10}" \
  -r "${LOCUST_SPAWN_RATE:-1}" \
  --run-time "${LOCUST_RUN_TIME:-1m}" \
  --host "${SETU_BASE_URL:-http://localhost:8002}" \
  --csv reports/setu \
  --csv-full-history \
  --html reports/index.html
```

### CI pass/fail behavior

- Passes when:
  - P95 < `SLA_P95_MS`
  - Error rate < `SLA_ERROR_RATE_PERCENT`
- Fails when:
  - no requests executed
  - SLA thresholds are violated

### GitHub Actions setup (non-local Setu)

Configure these in your repository before running `.github/workflows/setu-load-test.yml`.

Repository variables (`Settings -> Secrets and variables -> Actions -> Variables`):

- `SETU_BASE_URL` - full base URL for target Setu environment (example: `https://setu-perf.example.com`)
- `AUTH_BASE_URL` - full base URL for auth service (Parichay), example: `https://parichay-perf.example.com`
- `SETU_ADMIN_EMAIL` - platform login email used by `/api/v1/auth/platform-login`

Repository secrets (`Settings -> Secrets and variables -> Actions -> Secrets`):

- `SETU_ADMIN_PASSWORD` - password for `SETU_ADMIN_EMAIL`
- `SETU_BOOTSTRAP_SECRET` - bootstrap secret accepted by Setu/Kavach in target env

Optional tuning:

- Update `LOCUST_USERS`, `LOCUST_SPAWN_RATE`, `LOCUST_RUN_TIME`, `SLA_P95_MS`, and `SLA_ERROR_RATE_PERCENT` directly in `.github/workflows/setu-load-test.yml` for each environment profile.

## Validation and Logging

- Every bootstrap request includes:
  - `Content-Type: application/json`
  - `x-correlation-id: <uuid>`
- When `SETU_BOOTSTRAP_USE_AUTH=true`, requests also include `Authorization: Bearer <tenant or platform token>`.
- Failed responses are logged with:
  - status code
  - request payload
  - response body

## Temporary Pre-check

Before spawning load devices, the framework performs a single dependency pre-check:

- **Legacy mode** (`USE_DEVICE_POOL=false`): optional platform login on `AUTH_BASE_URL + SETU_AUTH_PATH` when `SETU_BOOTSTRAP_USE_AUTH=true`; otherwise bootstrap only. Uses `PRECHECK_VIN` and `SETU_BOOTSTRAP_SECRET`.
- **Device pool mode** (`USE_DEVICE_POOL=true`): uses the first entry in the merged pool (`devices_pool.json` plus `device_bootstrap_state.json` overrides). Fails fast if the pool is empty.

If this pre-check fails, the run aborts immediately with a clear dependency error message.

Pre-check controls:

- `PRECHECK_ENABLED` (default `true`)
- `PRECHECK_VIN` (default `TESTVIN0000000001`; legacy mode only)
- `PRECHECK_TIMEOUT_SECONDS` (default `10`)

## Device pool mode (multi-VIN bootstrap)

Use this when each simulated device must call Setu with a **real** `vin` and matching `bootstrap_secret` (for example after Abhilekh provisioning).

1. Fill `.env` with tenant login, `TENANT_ID`, `ABHILEKH_API_BASE`, `VARIANT_ID`, `ACTIVE_RELEASE_ID`, and optional metadata fields (see `.env.example`).
2. Run onboarding to create `ONBOARD_DEVICE_COUNT` devices and write JSON files:

```bash
cd load-testing
pip install -r requirements.txt
python onboard_devices.py
```

(`config.py` loads `load-testing/.env` via `python-dotenv`; you can still export overrides in the shell.)

Abhilekh create-device responses may include both `id` and `device_id`; onboarding and tenant APIs expect **`device_id`** in paths such as `GET/PATCH .../devices/{device_id}`. The script prefers `device_id` when present.

If provisioning routes differ in your deployment, set `ABHILEKH_DEVICE_BOOTSTRAP_PATH_TEMPLATES` (comma-separated templates with `{tenant_id}` and `{device_id}`). To skip bind when your stack returns 404 on PATCH, set `ONBOARD_BIND_RELEASE_OPTIONAL=true`.

To write the pool from known values without calling Abhilekh: `MANUAL_VIN`, `MANUAL_BOOTSTRAP_SECRET`, optional `MANUAL_DEVICE_ID` → `python seed_devices_pool.py`.

**Single device / rate limits:** Setu may return `429 BOOTSTRAP_RATE_LIMIT_DEVICE` if the same VIN bootstraps too often. Increase `LOCUST_WAIT_MIN` / `LOCUST_WAIT_MAX` (for example 35–40 seconds between tasks for one VIN), or onboard more devices (`N=10`) so Locust users spread load.

3. Enable pool mode and align Locust concurrency with pool size:

```bash
export USE_DEVICE_POOL=true
export LOCUST_USERS=10   # match len(devices_pool.json) for one user per VIN
locust ...
```

4. **Secret rotation:** after each successful bootstrap, Setu may return `next_bootstrap_secret`. The Locust process updates in-memory secrets and, on test stop, writes `DEVICE_SECRETS_STATE_JSON` (default `device_bootstrap_state.json`). The next run merges that file over `devices_pool.json` so you do not re-onboard devices for every perf run.

**Distributed workers:** secret rotation and `device_bootstrap_state.json` are only merged reliably in a **single Locust process** (local or master-only). With separate worker processes, use a single node for pool mode or accept that persisted rotation may be incomplete.

**Setu Authorization:** default curl for bootstrap often has **no** JWT; keep `SETU_BOOTSTRAP_USE_AUTH=false` unless your gateway requires a bearer token.

## Current validated flow

This is the latest implementation that has been validated in this repository:

1. Run `python onboard_devices.py` to create/prepare devices and write:
   - `devices_pool.json` (base VIN + bootstrap secret set)
   - `device_bootstrap_state.json` (latest secrets by VIN)
2. Run Locust with `USE_DEVICE_POOL=true`.
3. During bootstrap success responses, capture `next_bootstrap_secret` and keep it in memory.
4. On test stop, persist updated secrets to `device_bootstrap_state.json`.
5. Next run merges `device_bootstrap_state.json` over `devices_pool.json`, so the same VIN set can be reused without re-onboarding every run.

### Manual run: 1 device (debug/smoke)

```powershell
cd .\load-testing
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:N="1"
$env:ONBOARD_DEVICE_COUNT="1"
.\.venv\Scripts\python onboard_devices.py

$env:USE_DEVICE_POOL="true"
$env:LOCUST_USERS="1"
$env:LOCUST_SPAWN_RATE="1"
$env:LOCUST_RUN_TIME="1m"
$env:LOCUST_WAIT_MIN="35"
$env:LOCUST_WAIT_MAX="40"
$env:PRECHECK_ENABLED="true"
.\.venv\Scripts\python -m locust -f locustfile.py --headless -u 1 -r 1 --run-time 1m --host http://localhost:8002 --csv reports/setu_1 --csv-full-history --html reports/index_1.html
Copy-Item .\reports\index_1.html .\reports\index.html -Force
```

### Manual run: 10 devices (recommended perf baseline)

```powershell
cd .\load-testing
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:N="10"
$env:ONBOARD_DEVICE_COUNT="10"
.\.venv\Scripts\python onboard_devices.py

$env:USE_DEVICE_POOL="true"
$env:LOCUST_USERS="10"
$env:LOCUST_SPAWN_RATE="1"
$env:LOCUST_RUN_TIME="1m"
$env:LOCUST_WAIT_MIN="35"
$env:LOCUST_WAIT_MAX="40"
$env:PRECHECK_ENABLED="true"
.\.venv\Scripts\python -m locust -f locustfile.py --headless -u 10 -r 1 --run-time 1m --host http://localhost:8002 --csv reports/setu_10 --csv-full-history --html reports/index_10.html
Copy-Item .\reports\index_10.html .\reports\index.html -Force
```

### Why a 10-device run can show only 20 requests

If `LOCUST_WAIT_MIN/MAX` are ~35-40 seconds and run time is `1m`, each device usually sends:

- one request immediately after start, and
- one more request after the wait window.

So approximately `10 devices x 2 requests = 20` total requests.

## Using Setu Test Fixtures

For stable pre-check and bootstrap validation, source VIN/secret from Setu test files:

- `setu/tests/config.yaml`
  - `verify_inputs.bootstrap.vin`
- `setu/tests/secrets.yaml`
  - `secrets[<same_vin>]`

Rules:

- VIN key in `secrets.yaml` must exactly match `verify_inputs.bootstrap.vin`.
- Secret must be the current active plaintext bootstrap secret for that VIN.

Recommended local alignment:

- `load-testing/.env`:
  - `SETU_BASE_URL=http://localhost:8002`
  - `AUTH_BASE_URL=http://localhost:8000`
  - `PRECHECK_ENABLED=true`
  - `PRECHECK_VIN=<same_vin_from_setu_tests_config>`
  - `SETU_BOOTSTRAP_SECRET=<same_secret_from_setu_tests_secrets>`

Current example used in this setup:

- VIN: `1N4AL11DX6N338204`

## Notes for Setu Contract

- Typical local split-host setup:
  - Parichay auth: `AUTH_BASE_URL=http://localhost:8000`
  - Setu bootstrap: `SETU_BASE_URL=http://localhost:8002`
- Request strategy uses VIN-based bootstrap:
  - payload includes `vin` + `bootstrap_secret`
- **Legacy mode:** VIN is randomized per request (`data_generator.generate_vin`) to reduce duplicate collisions; `SETU_BOOTSTRAP_SECRET` is fixed from env.
- **Pool mode:** each Locust user sticks to one pool row; secrets update from `next_bootstrap_secret` when present.
- Platform auth token (legacy `auth.py`) is cached and refreshed on expiry or `401` when used.
- Tenant token (`tenant_auth.py`) is cached for onboarding and optional bootstrap Authorization.

## Troubleshooting: 503 BOOTSTRAP_ABHILEKH_UNAVAILABLE

If Setu is reachable but bootstrap returns `503` with `BOOTSTRAP_ABHILEKH_UNAVAILABLE`, networking to Setu is usually fine and the issue is commonly Setu runtime dependency targets.

Set these Setu runtime env values for local stack alignment:

- `PARICHAY_BASE_URL=http://localhost:8000`
- `ABHILEKH_BASE_URL=http://localhost:8003`
- `KAVACH_BASE_URL=http://localhost:8005`

Then restart Setu and verify:

- `http://localhost:8000/health`
- `http://localhost:8003/health`
- `http://localhost:8005/health`

Finally, run one bootstrap probe before load. Run Locust only after this returns `200`:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8002/api/v1/bootstrap" `
  -ContentType "application/json" `
  -Body '{"vin":"<precheck_vin>","bootstrap_secret":"<matching_secret>"}'
```
