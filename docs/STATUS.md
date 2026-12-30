# Development status

## Phase 15 - guided project setup, version 0.5.0

- The VS Code sidebar supports Detect project (folder, ZIP or public GitHub root), Set up a scan,
  Check local API and repeat runs. ZIP and GitHub imports use validated, separate local copies and
  never execute the project. The original input is unchanged.
- Guided setup creates GET-only settings after the user selects a running server, OpenAPI description,
  GET route prefixes and confirms authorization. Prefixes include child paths. The description must
  document the selected paths; credentials, dynamic paths, writes and resets require custom settings.
  Without a description the existing local check tests availability only.
- The full Python suite passed 75 tests; 26 focused import/setup tests passed after an additional ZIP
  skip refinement. Three editor tests passed. A ZIP-to-settings-to-live-scan test ran twice. The 0.5.0
  wheel is installed in the project environment; an isolated CLI detected a local ZIP; the VSIX was
  packaged and installed into an isolated VS Code extension directory.
- Public GitHub downloading uses a bounded GitHub archive and has mock coverage. The first real
  download attempt failed DNS resolution before network permission was granted. Private repos,
  specific branches, submodules and automatic server/dependency startup are not supported.
  A live editor UI walkthrough has not yet been verified.

### Additional verification

- After network permission was granted, the installed engine successfully imported the current public
  tester repository and the owner's earlier public API testing repository. The latter detected 58 files,
  10 candidate routes and one OpenAPI file. These figures describe static detection, not a live test.
- The 0.5.0 VSIX was installed into the user's normal VS Code extensions directory, and `code --list-extensions
  --show-versions` reported version 0.5.0. Reload VS Code. A visual walkthrough remains unverified.

## Phase 15 - intake engine increment

- `detect` accepts a folder, ZIP or public GitHub repository-root URL. Imported archives use separate
  managed local copies; detection never executes project code. GitHub support covers public repositories
  on their default branch. Dynamic routes and API test configuration still need review.
- Verified: 23 focused detection/import tests passed, including archive traversal, Windows separators,
  symlinks, collisions, bad archives, size limits, repeated imports and mocked GitHub redirects.
- Real GitHub downloading, the editor picker and guided scan setup are not yet verified in this increment.

## Phase 15 - editor intake increment

- Detect project now offers folder, ZIP or public GitHub input. Imported project copies are stored
  in extension storage and subsequent local checks use the extracted folder. Re-import to see changes.
- Three Node editor tests passed, including source selection and imported-root routing with a mock UI.
  Real editor interaction and a real GitHub download remain unverified. Guided settings are next.

## Implemented locally

- Python CLI, OpenAPI 3.0/3.1 JSON/YAML inspection and validated target settings.
- Scoped HTTP execution with separate identity sessions, cancellation, timeouts and request budgets.
- Schema-based valid and invalid inputs, bounded boundary cases, OpenAPI response-body links, configured ownership and idempotency rules, and custom assertions.
- Repeat verification, optional reproduction reduction, JSON/HTML reports, saved plans and pytest replay.
- Optional AI request-body suggestions, validated against the API schema.
- Loopback browser dashboard and a VS Code extension using the same engine.
- Evaluation against declared local fixtures and an optional limited Schemathesis catalog comparison.
- CI checks and local packaging instructions.

- VS Code extension 0.4.1 displays T/T++ with the selected logo and a matching activity-bar icon. The Marketplace publisher is not yet configured.

- Repeat runs retain the last scan, local check or explicit replay across extension restarts. Detection and inspection leave the last test unchanged.

- A live repeat test runs eight scans against a local service and detects a changed server response on the final two runs.

## Verification

Repeat-run changes passed three Node editor tests including twelve consecutive reruns and simulated extension restart. Extension 0.4.1 passed three Node editor tests and packaged successfully with npm run package. The package includes both icons. See decision.md for the underlying scope. Local sample APIs are authored fixtures. Independent real-world evaluation and actual VS Code UI installation remain outstanding.

## Limits

The scanner needs an API description and explicit rules for business behavior. It cannot guarantee finding every defect. Complex authentication, arbitrary business-rule inference, full OpenAPI compliance, general security scanning, and production load testing remain outside the verified coverage. AI suggestions require a configured provider and explicit opt-in.

## GitHub

The new repository is configured as origin. Earlier GitHub writes and local Git authentication failed; the interpreter fix was subsequently pushed successfully through the Git CLI to Autonomous-REST-API-Testing-Agent.

## Release verification

- Python 3.13 clean virtual environment installed successfully. The sandbox temporary directory needed a workspace-local TEMP path for the setuptools build.
- 42 Python tests passed.
- Three Node extension tests passed and TypeScript compiled.
- A Python wheel was built and installed. Its live scan found the two authored faults and replay passed against the corrected sample.
- A VSIX was built and installed into an isolated VS Code extension directory. The extension UI was tested with a mock VS Code API, without opening the editor.
- The optional Schemathesis comparison agreed on the public catalog contract with a ceiling of two requests per tool.
- The faulty fixture used 35 requests and found two declared issues. The corrected fixture used 27 requests and found none. Both planned coverage for four documented operations.
- The VSIX build warns that no license file is present. The package is marked UNLICENSED pending an owner decision.
- GitHub Actions is configured locally and has not run remotely. An independent third-party target has not been evaluated.

## Editor name update ? 2026-12-19

- Renamed the extension to **API Testing by Dheeksha**, including the flask icon label, sidebar, Output channel and progress notification. Version 0.2.1 retains the installed extension identifier.
- `npm.cmd test`: all three tests passed; TypeScript compiled. Existing trust and missing-Python checks passed.
- `npm.cmd run package`: built the ignored VSIX successfully; the existing missing-license warning remains.
- `code.cmd --install-extension editor_extension/autonomous-rest-api-tester-0.2.1.vsix --force`: installed successfully with permission after the sandbox blocked writes to the user extension directory.
- PowerShell blocked the npm.ps1 launcher; the npm.cmd launcher worked without changing execution policy.
- Live editor appearance remains uninspected. Reload the VS Code window if the old label is still visible.

## Repository interpreter fix - 2026-12-19

- Added `.vscode/settings.json` so this repository folder uses `.venv/Scripts/python.exe` for the extension instead of global Python, resolving the reported `No module named api_tester` setup error.
- The configured interpreter returned version 0.2.0 both directly and through Node's shell-free spawn, matching extension process creation. No engine code changed.
- `scan --config reports/yoru-chatbot/settings.yaml --dry-run` loaded 10 scenarios successfully.
- Yoru was initially unavailable on port 14743. Started its existing server with placeholder AI keys for the configured limited checks.
- `scan --config reports/yoru-chatbot/settings.yaml --output reports/yoru-chatbot/scan --progress` completed: nine passes and one inconclusive result for POST /chat without a body (HTTP 500). Exit code 1 was observed. The ignored report is at `reports/yoru-chatbot/scan/report.html`.
- No reset is configured for confirming the state-changing candidate. Valid chat answers and external AI calls were not exercised. Live VS Code interaction remains unverified; the setting is read on each scan.

## Agentic Lending System local evaluation - 2026-12-19

- Located the owner's project at `C:\Users\dheek\projects\agentic_lending_system`. Inspected its source and imported the original FastAPI app from an isolated test working directory. No lending source edits or dependency installations were made.
- Captured FastAPI's generated OpenAPI description. Tested all five registered operations: GET /, POST /apply/, POST /agent/ocr/both, POST /agent/kyc/ and POST /agent/income/upload_and_verify. A test-only, token-protected reset route reseeds the isolated SQLite database between cases.
- `scan --config reports/agentic-lending/settings.yaml --dry-run`: 38 planned scenarios. Live scan with `--progress`: 36 passes, two confirmed KYC failures, 99 requests within the 160-request limit, exit 1. Both candidates reproduced after clean resets: optional PAN triggers `None.lower()`, and KYCResult rejects the supplied `pan_verified` field (the supplied `face_match_score` is also absent from the model).
- `python -m pytest reports/agentic-lending/test_lending.py -q --tb=short -p no:cacheprovider --junitxml=reports/agentic-lending/supplemental-results.xml`: final result 23 passed, six failed, exit 1, 38 supplemental HTTP requests within a separate 70-request ceiling. These are target failures; several checks share a cause. Earlier focused iterations reproduced the OCR/parser failures before adding the real intake/upload/KYC workflow and optional-bank upload case.
- Supplemental coverage includes intake persistence, supported DOB normalization, required form validation, unknown IDs, synthetic PNG Aadhaar/PAN uploads, combined OCR, successful synthetic salary and salary/bank verification, malformed-image handling, parser checks, and an intake -> upload -> KYC chain. The chain reaches KYC and returns HTTP 500.
- Parser defects reproduced: Aadhaar's whitespace regex can absorb the DOB year across a newline; the salary-name regex can include the next Employee ID line. The tested PAN image yields the name `I` and is rejected; that layout result does not establish general real-document accuracy. Aadhaar and combined OCR upload checks also failed.
- Negative income/loan amount, zero tenure, malformed email and future DOB were accepted. These are recorded as input-policy observations requiring requirements, not confirmed lending-policy violations. Several agent errors return HTTP 200 with error objects. KYC's field labelled aadhaar_match compares PAN fields; this was noted in source, not independently verified past the blocking failures.
- Fraud, scoring, explanation and status router files are empty and unregistered. Their end-to-end behavior could not be tested. PDFs, real applicant documents, concurrency, external services and a clean dependency installation were not exercised. Pydantic reports deprecated V1-style validators. Missing direct OCR dependencies in the supplied requirements need review before a clean install.
- The original lending.db hash matched before and after. Generated settings, reset credential, scripts and reports remain ignored under reports/agentic-lending/. Combined results: summary.html; shared API results: scan/report.html. Local README.md contains repeat commands. Product-wide source discovery, unit execution and multipart support remain proposed capabilities; the supplemental script is specific to this evaluation.

## Phase 13 - local project detection, 2026-12-19

- Installed engine and VSIX 0.3.0 locally. Verified extension registration. The VS Code UI has
  automated mock coverage and has not been checked visually. The user-level tester interpreter
  points to the project's virtual environment and will need updating if that folder moves.
- 47 pytest checks passed using a fresh temporary directory. Three npm tests passed.
- Installed CLI scan and replay of the faulty sample each reported seven passes and two confirmed
  findings with the project overview in HTML and JSON. No new live tests ran against user apps.
- Local detection found 11 declarations across the chatbot sources and five in the lending project.
  The tester itself now uses its package description and excludes the nested shopping fixture.
- Static hints can miss dynamic routes, nested request types and configuration. No automatic
  settings generation, server launch, or validation that a folder matches the running server.

## Phase 14 - repeatable folder checks, 2026-12-19

- Installed 0.4.0 engine and extension. Verified VS Code registration, with mocked editor tests
  rather than a live visual check. 49 pytest tests and 3 Node tests passed.
- Repeated the editor scan 12 times with unresolved notifications and distinct output paths.
  Ran 10 local GET checks against the same sample server without a spec in the Python test,
  and separately verified 10 fresh installed CLI runs with individual reports.
- Installed detection read the chatbot (11 route declarations, two package checks) and lending
  source (five route declarations, 37 Python syntax checks). These were offline checks.
- Live quick checks need a running HTTP server on 127.0.0.1 and selected fixed GET routes.
  Detailed contract tests still use settings. Detection does not run arbitrary repositories,
  assess AI accuracy or guarantee full route coverage.
