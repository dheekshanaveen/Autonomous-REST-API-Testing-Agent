# Development status

## Foundation

The Python package, CLI entry point, installation instructions and initial command tests are in place.

## Next

Implement validated settings and OpenAPI inspection. The testing engine, reports, dashboard and editor integration are still planned.

## Verification

- `python -m pytest -q` passed 2 tests.
- `python -m api_tester --version` returned 0.1.0 with `src` on the Python path.
- `python -m pip wheel . --no-build-isolation --no-deps --wheel-dir dist` built the package.
- The Windows Python environment printed a pyreadline cleanup warning after pytest. The tests exited successfully.

## Git

The supplied new GitHub repository is connected as origin. The GitHub connector returned HTTP 403 on write. Local Git could not access the credential store. Commits remain local until authentication is restored.

## Planning updates

Added decision.md as the single record of decisions and expanded phase prompts with acceptance checks. The build plan describes future work. No API scanner or editor integration has been implemented yet.

## API description and settings

Added OpenAPI inspection, validated target settings and a CLI inspect command. Local reference resolution and supported features are bounded. The engine and interfaces remain in development.

Verification passed 7 tests.

## Request execution

Added scoped HTTP execution, separate identity sessions, request budgets, cancellation and redacted result output. Verification passed 16 tests. The Windows environment continued to print the pyreadline cleanup warning after pytest exited successfully.

## Testing engine and reports

Implemented schema-based controls and invalid inputs, configured ownership checks, repeat verification, optional reduction and JSON/HTML reports. Saved plans with redacted fields require review before replay.

The local HTTP fixture demonstrates response schema and ownership defects. The corrected fixture is tested with the saved plan. The engine does not infer arbitrary business rules or automatically resolve every path parameter.

Verification passed 31 tests, including live HTTP scans. AI assistance, dashboard, editor integration and evaluation remain in progress.

## Optional AI and local dashboard

Implemented optional validated AI body suggestions and a loopback dashboard with scan, cancellation, progress and replay. Reports now include a pytest replay file. The AI provider is disabled by default.

Verification passed 34 tests, including a live dashboard scan and replay. The real external AI provider was not contacted in automated tests.

## Editor extension

The VS Code adapter compiles and packages locally. Two Node process tests passed. A VSIX was built. Installing and exercising it in an actual editor remains to be checked.

See editor_extension/README.md for installation.
