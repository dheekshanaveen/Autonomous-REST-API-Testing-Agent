# Project steps

## 1. Understand the flow

Settings → OpenAPI reader → test planner → HTTP runner → result checks → repeat verification → report.

- `settings.py` reads the target and permissions.
- `read_api.py` reads the API description.
- `plan_tests.py` prepares requests and scenarios.
- `run_requests.py` sends requests and records responses.
- `check_results.py` checks the responses.
- `repeat_tests.py` verifies suspected findings.
- `write_reports.py` writes the final report.
- `scan_api.py` connects these steps.

## 2. Set up locally

From the project folder in PowerShell, using Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
```

The existing local environment may already be installed. You can run its Python directly without activating it.

## 3. Run the sample

In the first terminal:

```powershell
.\.venv\Scripts\python.exe fixtures/sample_api.py --faults
```

In a second terminal, from the same folder:

```powershell
.\.venv\Scripts\python.exe -m api_tester scan --config fixtures/scan_settings.yaml --output reports/sample
```

Open `reports/sample/report.html`. The sample has a response type fault and a private-item ownership fault. Exit code 1 indicates a confirmed finding.

## 4. Replay after correction

Stop the sample server with Ctrl+C. Start it without faults:

```powershell
.\.venv\Scripts\python.exe fixtures/sample_api.py
```

In the second terminal:

```powershell
.\.venv\Scripts\python.exe -m api_tester replay --config fixtures/scan_settings.yaml --plan reports/sample/test_plan.json --output reports/fixed
```

Open `reports/fixed/report.html`. Exit code 0 means attempted checks passed. Code 2 means setup or checks were incomplete.

## 5. Use the interfaces

Start the browser dashboard with:

```powershell
.\.venv\Scripts\python.exe -m api_tester dashboard --open
```

For VS Code extension setup, follow `editor_extension/README.md`. The extension uses the same Python engine.

## 6. Test another authorized API

Copy the sample settings, replace the target and API description, set the scope and add only rules you can verify. Inspect the plan with `scan --dry-run` before scanning. Keep secrets in environment variables.

## 7. Review development progress

See `docs/STATUS.md` for verification and limitations, `docs/BUILD_PLAN.md` for the development phases and `decision.md` for recorded decisions. Independent third-party evaluation remains outstanding.
