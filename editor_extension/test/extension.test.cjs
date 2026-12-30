const test = require("node:test");
const assert = require("node:assert/strict");
const Module = require("node:module");

test("registers commands, respects trust and opens the scan report", async () => {
    const commands = new Map();
    const opened = [];
    const calls = [];
    const state = new Map();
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
            showQuickPick: async options => options[0],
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
    engine.startEngine = (python, args, cwd, output) => {
        if (args[0] === "detect") output(JSON.stringify({
            name: "demo", summary: "Example", routes: [], file_checks: {}, parse_issues: [],
            local_get_paths: ["/health"], port_hints: [], warnings: [], languages: [], frameworks: [],
            libraries: [], services: [], entry_points: [], start_hints: [], access_hints: [], openapi: ["api.yaml"], settings: [],
            project_root: args.includes("--projects-dir") ? "copied project" : args[1],
            source_kind: args.includes("--projects-dir") ? "zip" : "folder", import_skipped: 0
        }));
        calls.push({ python, args, cwd });
        return { child: { kill() {} }, finished: Promise.resolve(0) };
    };
    const originalLoad = Module._load;
    Module._load = function(request, ...args) {
        return request === "vscode" ? fake : originalLoad.call(this, request, ...args);
    };
    try {
        require("../out/extension.js").activate({
            globalStorageUri: { fsPath: process.cwd() }, extensionPath: process.cwd(), subscriptions: [], workspaceState: { get: key => state.get(key), update: async (key, value) => { state.set(key, value); } }
        });
        assert.equal(commands.size, 9);
        await commands.get("apiTester.scan")();
        await commands.get("apiTester.detect")();
        assert.equal(calls.length, 0);
        fake.workspace.isTrusted = true;
        await commands.get("apiTester.scan")();
        assert.equal(calls[0].args[0], "scan");
        assert.equal(calls[0].args[2], "settings.yaml");
        assert.ok(opened[0].endsWith("report.html"));
        assert.ok(calls[0].args.includes("--project"));
        fake.window.showInformationMessage = () => new Promise(() => {});
        for (let i = 0; i < 12; i++) await commands.get("apiTester.again")();
        assert.equal(calls.length, 13);
        assert.equal(new Set(calls.map(c => c.args[c.args.indexOf("--output") + 1])).size, 13);
        fake.window.showOpenDialog = async options => {
            assert.equal(options.canSelectFolders, true);
            return [{ fsPath: "different project" }];
        };
        await commands.get("apiTester.detect")();
        assert.deepEqual(calls.at(-1).args, ["detect", "different project"]);
        assert.equal(opened.length, 1);
        await commands.get("apiTester.again")();
        assert.equal(calls.at(-1).args[0], "scan", "detect does not replace the last test");
        assert.equal(calls.at(-1).args[2], "settings.yaml");
        // A new extension activation represents an editor restart.
        require("../out/extension.js").activate({
            globalStorageUri: { fsPath: process.cwd() }, extensionPath: process.cwd(),
            subscriptions: [], workspaceState: {
                get: key => state.get(key), update: async (key, value) => { state.set(key, value); }
            }
        });
        await commands.get("apiTester.again")();
        assert.equal(calls.at(-1).args[0], "scan", "last test survives restart");
        assert.notEqual(calls.at(-1).args.at(-2), calls.at(-2).args.at(-2));
        await commands.get("apiTester.detect")(); // rediscover after restart
        fake.window.showInputBox = async () => "8080";
        fake.window.showQuickPick = async paths => paths;
        await commands.get("apiTester.local")();
        assert.deepEqual(calls.at(-1).args.slice(0,6), ["local", "different project", "--port", "8080", "--allow-get", "/health"]);
        fake.window.showQuickPick = async () => ({ label: "ZIP file" });
        fake.window.showOpenDialog = async options => {
            assert.deepEqual(options.filters, { "Supported files": ["zip"] });
            return [{ fsPath: "my project.zip" }];
        };
        await commands.get("apiTester.detect")();
        assert.deepEqual(calls.at(-1).args.slice(0, 2), ["detect", "my project.zip"]);
        assert.ok(calls.at(-1).args.includes("--projects-dir"));
        fake.window.showQuickPick = async paths => paths;
        await commands.get("apiTester.local")();
        assert.equal(calls.at(-1).args[1], "copied project", "local checks use the extracted project");
        fake.window.showQuickPick = async () => ({ label: "GitHub repository" });
        fake.window.showInputBox = async () => "https://github.com/example/project";
        await commands.get("apiTester.detect")();
        assert.deepEqual(calls.at(-1).args.slice(0, 2), ["detect", "https://github.com/example/project"]);
        assert.ok(calls.at(-1).args.includes("--projects-dir"));
        fake.window.showInputBox = async () => "http://127.0.0.1:8000";
        fake.window.showQuickPick = async options => typeof options[0] === "object" ? options[0] : options;
        fake.window.showWarningMessage = async () => undefined;
        const beforeCancelledSetup = calls.length;
        await commands.get("apiTester.setup")();
        assert.equal(calls.length, beforeCancelledSetup, "cancelling authorization creates no settings");
        fake.window.showWarningMessage = async () => "Authorize and create settings";
        await commands.get("apiTester.setup")();
        assert.equal(calls.at(-1).args[0], "prepare-settings");
        assert.ok(calls.at(-1).args.includes("--confirm-authorized"));
        assert.ok(calls.at(-1).args.includes("/health"));
        assert.ok(calls.at(-1).args.includes("copied project" + require("node:path").sep + "api.yaml"));
        await commands.get("apiTester.report")();
        assert.ok(opened.at(-1).endsWith("report.html"));
    } finally {
        Module._load = originalLoad;
        engine.startEngine = originalStart;
    }
});
