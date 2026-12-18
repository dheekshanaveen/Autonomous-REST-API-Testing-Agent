# API Tester for VS Code

Install the Python package from the repository first with `python -m pip install -e .`.
Build this extension with `npm ci`, `npm test` and `npm run package` from this folder.
Install the resulting VSIX using Extensions → Install from VSIX.

Open a trusted workspace. Set `apiTester.pythonPath` to the Python executable that has
the package installed. Use the command palette and search for **API Tester**.
Select a settings file to scan, or an OpenAPI file to inspect. Replay requires a saved
plan and a settings file for the target. Reports are stored under `.api-tester/reports`
in the workspace. Use the cancellation command or progress notification to stop a run.
The CLI and browser dashboard also work independently.
