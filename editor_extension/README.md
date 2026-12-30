# T/T++

In a trusted VS Code workspace, click the T/T++ icon and choose **Detect project**.
Select a local folder, ZIP or public GitHub repository root link. ZIP/GitHub inputs are copied into
extension storage; re-import to see source changes. The Output panel shows the copy location,
summary, detected routes and file checks. Detection never runs or installs the selected code.

To prepare a real scan choose **Set up a scan**. Start your API server, provide its address, choose
an OpenAPI file or a same-origin URL, and select the fixed GET path prefixes you authorize. After
confirmation, T/T++ creates settings and offers **Run scan** or **Open settings**. A prefix also permits
child paths. This initial setup does not configure credentials, write methods, ownership or resets.
If no API description is available, use Check local API for basic availability checks instead.

Choose Check local API for simple availability tests. Enter the port of your
running local HTTP server and select up to 20 GET paths safe to repeat. This
uses no settings file or OpenAPI file. Run again starts the last API check, scan or saved-plan replay again using the
current files. It remains available after a VS Code restart. Folder detection
does not replace the last test. Each run makes a separate local report. Run scan with settings and Replay still support full reports.
Use the installed Python engine in a virtual environment.

Run scan with settings asks for a settings YAML file. The extension uses the Python engine
configured by `apiTester.pythonPath`. Point it to the Python executable where
the engine is installed. A trusted workspace is required.

The Output panel shows each completed check and its result. The sidebar shows
scan progress and the final result. Reports open in your browser.

## Local installation

Build with `npm ci` and `npm run package` from this folder. Install the resulting
VSIX using **Extensions: Install from VSIX**. Reload VS Code if prompted.

The CLI and browser dashboard also work independently.

ZIP imports have size and file-count limits and reject traversal, links and encrypted entries.
Dependency folders, Git metadata and .env files are skipped. Only public default-branch GitHub
repository root links are currently supported. Imported copies remain in extension storage and are
needed for later scans until removed. The repository or archive is never automatically executed.

A scan generates a fresh plan. Replay runs the saved plan again. Both send new
requests. Start the target first and reset its data where needed. Reports are
saved in the extension storage so Open report can find them later.
