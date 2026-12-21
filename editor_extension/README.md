# T/T++

In a trusted VS Code workspace, click the checkmark icon and choose Detect project.
Select any local source folder. The Output panel shows the summary and file checks.
Detection never runs the selected code or opens a browser.

Choose Check local API for simple availability tests. Enter the port of your
running local HTTP server and select up to 20 GET paths safe to repeat. This
uses no settings file or OpenAPI file. Run again starts the last API check, scan or saved-plan replay again using the
current files. It remains available after a VS Code restart. Folder detection
does not replace the last test. Each run makes a separate local report. Run scan with settings and Replay still support full reports.
Use the installed Python engine in a virtual environment.

Run scan asks for a settings YAML file. The extension uses the Python engine
configured by `apiTester.pythonPath`. Point it to the Python executable where
the engine is installed. A trusted workspace is required.

The Output panel shows each completed check and its result. The sidebar shows
scan progress and the final result. Reports open in your browser.

## Local installation

Build with `npm ci` and `npm run package` from this folder. Install the resulting
VSIX using **Extensions: Install from VSIX**. Reload VS Code if prompted.

The CLI and browser dashboard also work independently.

A scan generates a fresh plan. Replay runs the saved plan again. Both send new
requests. Start the target first and reset its data where needed. Reports are
saved in the extension storage so Open report can find them later.
