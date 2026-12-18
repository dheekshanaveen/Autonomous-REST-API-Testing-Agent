# AI API Testing by Dheeksha

The VS Code Activity Bar has an **AI API Testing by Dheeksha** icon. Select it
to see Run scan, Open report, Inspect OpenAPI, Replay saved plan and Cancel scan.

Run scan asks for a settings YAML file. The extension uses the Python engine
configured by `apiTester.pythonPath`. Point it to the Python executable where
the engine is installed. A trusted workspace is required.

The Output panel shows each completed check and its result. The sidebar shows
scan progress and the final result. Reports open in your browser.

## Local installation

Build with `npm ci` and `npm run package` from this folder. Install the resulting
VSIX using **Extensions: Install from VSIX**. Reload VS Code if prompted.

The CLI and browser dashboard also work independently.
