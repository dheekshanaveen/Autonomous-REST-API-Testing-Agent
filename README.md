# Autonomous REST API Testing Agent

A local engine that generates API tests from OpenAPI, executes scoped requests, checks results and writes reproducible reports. A browser dashboard and editor extension are planned.

## Install

Use Python 3.11 or newer. From the repository folder in PowerShell, run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
```

## Try the local sample

Open one terminal and start the deliberately faulty sample API.

```powershell
python fixtures/sample_api.py --faults
```

In a second terminal with the environment activated, run

```powershell
api-tester inspect fixtures/sample_api.yaml
api-tester scan --config fixtures/scan_settings.yaml --output reports/sample --minimize
```

Open `reports/sample/report.html`. The JSON report and saved test plan are in the same folder. The sample has a response type fault and a private item ownership fault. The scanner checks live HTTP responses.

Stop the sample server with Ctrl+C, then start it without `--faults`. Replay the saved plan against the corrected sample.

```powershell
python fixtures/sample_api.py
api-tester replay --config fixtures/scan_settings.yaml --plan reports/sample/test_plan.json --output reports/fixed
```

Run the replay command in the second terminal. A confirmed finding returns exit code 1. Inconclusive or incomplete execution returns 2. Passing attempted checks return 0.

## Configure another API

Start with `fixtures/scan_settings.yaml`. Set the authorized target origin, OpenAPI file or same-origin URL, allowed paths and methods, request budget and timeout. Supply identities through environment variables using values such as `env:TEST_OWNER_AUTH` for a full header value. Add ownership rules only when the API has a known privacy policy and identity endpoint.

State-changing findings require a configured reset endpoint and `allow_reset: true` to be confirmed. The endpoint must be within the allowed paths and POST must be permitted. Reset clears the target's test data, so configure it only for a dedicated test environment. Without a reset, state-changing candidates remain inconclusive.

Use `--dry-run` with scan to inspect the generated plan before execution. Only configured targets are tested. The current reader supports OpenAPI 3.0 and 3.1 JSON schemas with bounded local references. It skips unsupported operations and reports why. The tool supports JSON bodies and configured header identities. Complex authentication, non-JSON bodies and general business-rule inference remain limited.

## Project navigation

- `read_api.py` reads the API description.
- `plan_tests.py` creates requests and configured ownership scenarios.
- `run_requests.py` sends requests within the configured scope.
- `check_results.py` compares responses with rules.
- `repeat_tests.py` verifies repeatable findings.
- `reduce_tests.py` optionally shortens confirmed reproductions.
- `write_reports.py` creates reports and saves plans.
- `decision.md` records project decisions.
- `docs/STATUS.md` records progress and verification.
- `docs/BUILD_PLAN.md` contains the development roadmap.

Keep scans within an explicitly authorized test environment. Reports may contain application data even after common secret fields are redacted. Review them before sharing.

## Dashboard and AI

Run `api-tester dashboard --open` from the repository folder. Enter a settings file, run a scan and open its report. Replay uses the last saved plan with the selected settings file. Stop the dashboard with Ctrl+C.

Optional AI suggestions require `API_TESTER_AI_URL` (the full chat completions endpoint), `API_TESTER_AI_MODEL` and `API_TESTER_AI_KEY` in the environment. Run `api-tester scan --config fixtures/scan_settings.yaml --ai` to opt in. Operation and field names and schema structure are sent to the configured provider. Suggestions are validated before use. Model availability and output depend on the provider.

Each report folder includes `test_replay_report.py`. Set `API_TESTER_CONFIG` to an authorized settings file and run `python -m pytest path/to/test_replay_report.py`. It fails if a saved check does not pass.

## VS Code

Install the Python package, then follow [editor_extension/README.md](editor_extension/README.md) to build and install the local VSIX. The extension uses the same Python engine and reports.
