# Development status

## Implemented locally

- Python CLI, OpenAPI 3.0/3.1 JSON/YAML inspection and validated target settings.
- Scoped HTTP execution with separate identity sessions, cancellation, timeouts and request budgets.
- Schema-based valid and invalid inputs, bounded boundary cases, OpenAPI response-body links, configured ownership and idempotency rules, and custom assertions.
- Repeat verification, optional reproduction reduction, JSON/HTML reports, saved plans and pytest replay.
- Optional AI request-body suggestions, validated against the API schema.
- Loopback browser dashboard and a VS Code extension using the same engine.
- Evaluation against declared local fixtures and an optional limited Schemathesis catalog comparison.
- CI checks and local packaging instructions.

## Verification

See the latest entries in decision.md for verified commands and results. Local sample APIs are authored fixtures. Independent real-world evaluation and actual VS Code UI installation remain outstanding.

## Limits

The scanner needs an API description and explicit rules for business behavior. It cannot guarantee finding every defect. Complex authentication, arbitrary business-rule inference, full OpenAPI compliance, general security scanning, and production load testing remain outside the verified coverage. AI suggestions require a configured provider and explicit opt-in.

## GitHub

The new repository is configured as origin. GitHub writes and local Git authentication failed in this environment. Local commits are ready to push after authentication is restored.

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
