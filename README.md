# Autonomous REST API Testing Agent

A local engine that generates API tests from OpenAPI, executes scoped requests, checks results and writes reproducible reports. It also includes a local browser dashboard and VS Code extension.

## Install

Use Python 3.11 or newer. From the repository folder in PowerShell, run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
```

## Detect a project before testing

From a trusted VS Code workspace open **T/T++ -> Detect project**. Choose a local folder, a ZIP
file or a public GitHub repository root URL. GitHub imports use the default branch. ZIP and GitHub
imports are copied into extension storage; choose Detect project again to import later changes. The
Output panel shows the copy location, detected clues and skipped archive entries. The extension does
not execute or install the selected project.
It checks Python parsing, basic notebook structure and package metadata where supported.
These file checks do not measure model quality or run the project's own tests.

For an already running local HTTP server use **Check local API**. Enter the port and select up to
20 literal GET paths you own and know are safe to repeat. No OpenAPI or YAML required.
HTTP 2xx passes availability only. Other responses need review. Repeated 5xx results are findings.
No redirects, credentials or request bodies are used. Response bodies are omitted from this report.
**Run again** reuses the last action and inputs in this session. File changes are read on every run.
The extension saves fresh scan reports in VS Code extension storage and offers **Open report**.
Use the installed engine in a virtual environment and set apiTester.pythonPath to its absolute Python path.

For a contract scan, start the target API yourself and choose **Set up a scan**. Provide its server
origin, select an OpenAPI file or same-origin URL and choose detected fixed GET paths. If no GET path
was detected, enter one from the API description. After you explicitly confirm authorization, the
tool creates settings and offers to run the scan or open those settings. The generated settings allow
GET only; each chosen path is a prefix and also permits child paths. The description must document
those GET paths. Authentication, POST and other methods, ownership rules and reset require separately
reviewed settings. If there is no API description, use Check local API for availability only.

From the tester directory, try the same workflow on the sample:

```powershell
python -m api_tester detect fixtures --output reports/overview
Invoke-Item reports/overview/project.html
```

Use any local folder in place of fixtures. Omit --output for JSON on stdout.
For a ZIP or a public repository, use `python -m api_tester detect path/to/project.zip` or
`python -m api_tester detect https://github.com/owner/repository`. Use `--projects-dir` to choose
where fresh archive copies are stored. Imported projects are not started automatically.
With the sample server running on port 8766, try
`python -m api_tester local fixtures --port 8766 --allow-get /catalog --progress`.
Add `--project fixtures` to scan or replay to include an overview in report.html and report.json.
Detection reads local files only. It never starts the application, sends requests or authorizes a scan.
Review possible start commands and settings before use. A full contract scan needs a running API,
its OpenAPI description and authorized settings. The source folder and configured target can differ.

The detector looks for common FastAPI, Flask, Express and Fastify declarations and local OpenAPI 3
files. It uses a short package description when available and infers possible features from route names.
Services, inputs, authentication and ports are clues. Dynamic routes, mounted prefixes, model fields
and runtime configuration may be missing. Multiple declarations can describe the same endpoint.
It skips hidden paths, links, common generated folders, tests and nested fixtures/examples.
Limits include 10,000 entries, about 20 MB total, 512 KB per file and 500 route declarations.
Review reports before sharing because local filenames, route names and project metadata can be private.
ZIPs are checked for unsafe paths, links, encrypted entries and size limits. The importer skips Git
metadata, common environment/dependency folders and .env files. It accepts archives up to 80 MiB,
10,000 entries, 25 MiB per extracted entry and 200 MiB expanded; malformed or larger archives are rejected.
Public GitHub root URLs use an archive of the default branch, without submodules. Private repositories,
branch-specific links and authenticated GitHub downloads are not supported. Imported copies remain
on disk and can be removed when no saved test needs them.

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

## Evaluation

Run `python -m evaluation.evaluate` from the repository root. The default manifest starts faulty and corrected local sample APIs and records findings, missed and unexpected declared categories, request counts, runtime and planned operation coverage.

For the optional Schemathesis comparison, install `python -m pip install -e ".[evaluation]"` and run `python -m evaluation.evaluate --schemathesis`. The comparison covers only the public catalog response contract, with a ceiling of two requests per tool. It does not compare ownership detection.

To evaluate an independent authorized target, add a manifest entry with a `config` path relative to the manifest. Set `expected` to a list of reviewed finding categories or null when ground truth is unknown. Review unexpected findings manually before calling them false positives.

## Configured rules

For APIs that promise idempotent creation, add an `idempotency` entry to the settings file. For example

```yaml
idempotency:
  - operation: createItem
    identity: owner
    key: local-test-key
    id_pointer: /id
    body: {name: sample}
```

Use a dedicated test environment and a reset endpoint for repeat verification of state-changing rules. Custom `scenarios` can also define ordered steps and assertions. See `src/api_tester/data_types.py` for the saved scenario fields and `src/api_tester/check_results.py` for supported checks.

The generated report includes planned operation coverage and possible causes for confirmed findings. Possible causes are hypotheses for review. An unsuccessful setup produces a report with the error type when the output folder is writable.

## Build checks

Run `python -m pytest -q` from the root. From `editor_extension`, run `npm ci`, `npm test` and `npm run package`. The resulting VSIX can be installed locally. No package is published automatically.

## Reproducible Windows environment

For the verified Windows Python 3.13 development environment, install `python -m pip install -r requirements-lock.txt` and then `python -m pip install -e . --no-deps`. Other supported Python versions can use `python -m pip install -e ".[dev,evaluation]"`.

The generated wheel is in `dist/` and the local VSIX is in `editor_extension/` after building. Both are excluded from Git. The extension was installed in an isolated VS Code directory for verification. To use it in your normal editor, install the VSIX from the Extensions menu and set `apiTester.pythonPath` to the Python environment containing the package.

## Read the project

- [PRD.md](PRD.md) explains the product and its boundaries.
- [ASSUMPTIONS.md](ASSUMPTIONS.md) lists the conditions the tool relies on.
- [STEPS.md](STEPS.md) walks through the code and local commands.
