const test = require("node:test");
const assert = require("node:assert/strict");
const Module = require("node:module");

test("registers commands, respects trust and opens the scan report", async () => {
    const commands = new Map();
    const opened = [];
    const calls = [];
    const output = { show() {}, append() {}, appendLine() {}, dispose() {} };
    const fake = {
        EventEmitter: class { constructor() { this.event = () => {}; } fire() {} dispose() {} },
        TreeItem: class { constructor(label) { this.label = label; } },
        ThemeIcon: class {},
        ProgressLocation: { Notification: 1 },
        Uri: { file: fsPath => ({ fsPath }) },
        workspace: {
            isTrusted: false, workspaceFolders: [{ uri: { fsPath: process.cwd() } }],
            getConfiguration: () => ({ get: () => "python" }),
            fs: { stat: async () => ({}) }
        },
        window: {
            registerTreeDataProvider: () => ({ dispose() {} }),
            createOutputChannel: () => output,
            showWarningMessage: async () => {},
            showErrorMessage: async () => {},
            showOpenDialog: async () => [{ fsPath: "settings.yaml" }],
            showInformationMessage: async () => "Open Report",
            withProgress: async (_options, run) => run({}, {
                isCancellationRequested: false, onCancellationRequested: () => ({ dispose() {} })
            })
        },
        commands: { registerCommand: (name, fn) => { commands.set(name, fn); return { dispose() {} }; } },
        env: { openExternal: async uri => { opened.push(uri.fsPath); return true; } }
    };
    const engine = require("../out/process.js");
    const originalStart = engine.startEngine;
    engine.startEngine = (python, args, cwd) => {
        calls.push({ python, args, cwd });
        return { child: { kill() {} }, finished: Promise.resolve(0) };
    };
    const originalLoad = Module._load;
    Module._load = function(request, ...args) {
        return request === "vscode" ? fake : originalLoad.call(this, request, ...args);
    };
    try {
        require("../out/extension.js").activate({
            subscriptions: [], workspaceState: { get: () => undefined, update: async () => {} }
        });
        assert.equal(commands.size, 5);
        await commands.get("apiTester.scan")();
        assert.equal(calls.length, 0);
        fake.workspace.isTrusted = true;
        await commands.get("apiTester.scan")();
        assert.equal(calls[0].args[0], "scan");
        assert.equal(calls[0].args[2], "settings.yaml");
        assert.ok(opened[0].endsWith("report.html"));
    } finally {
        Module._load = originalLoad;
        engine.startEngine = originalStart;
    }
});
