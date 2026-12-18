# Autonomous REST API Testing Agent

A local testing engine for REST APIs. The planned interfaces are a command line, a browser dashboard and an editor extension. All interfaces will use the same engine and reports.

## Current status

The project foundation is ready. API inspection, test execution and reporting are planned in later phases. See [the status](docs/STATUS.md) for verified progress.

## Local setup

Use Python 3.11 or newer. From this folder, create and activate a virtual environment in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m api_tester --version
python -m pytest
```

The installed command is `api-tester`. Run `api-tester --help` to see available commands.

## Planned structure

- `src/api_tester/` contains the engine and interfaces.
- `tests/` checks the engine.
- `docs/STATUS.md` records completed work and verification.

Reports and local credentials will stay outside version control.
