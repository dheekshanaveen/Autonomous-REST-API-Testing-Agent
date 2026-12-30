import * as vscode from "vscode";
import { randomUUID } from "node:crypto";
import * as path from "node:path";
import { startEngine, Engine } from "./process";

class TesterSidebar implements vscode.TreeDataProvider<vscode.TreeItem> {
    private readonly changes = new vscode.EventEmitter<vscode.TreeItem | undefined>();
    readonly onDidChangeTreeData = this.changes.event;
    status = "Ready to scan";

    refresh(status: string) {
        this.status = status;
        this.changes.fire(undefined);
    }

    getTreeItem(item: vscode.TreeItem) { return item; }

    getChildren(): vscode.TreeItem[] {
        const status = new vscode.TreeItem(this.status);
        status.iconPath = new vscode.ThemeIcon("info");
        const actions: [string, string, string][] = [
            ["Detect project", "apiTester.detect", "folder-opened"],
            ["Set up a scan", "apiTester.setup", "settings-gear"],
            ["Check local API", "apiTester.local", "plug"],
            ["Run again", "apiTester.again", "refresh"],
            ["Run scan with settings", "apiTester.scan", "play"],
            ["Open report", "apiTester.report", "file-code"],
            ["Inspect OpenAPI", "apiTester.inspect", "search"],
            ["Replay saved plan", "apiTester.replay", "debug-restart"],
            ["Cancel scan", "apiTester.cancel", "stop"]
        ];
        return [status, ...actions.map(([label, command, icon]) => {
            const item = new vscode.TreeItem(label);
            item.iconPath = new vscode.ThemeIcon(icon);
            item.command = { command, title: label };
            return item;
        })];
    }

    dispose() { this.changes.dispose(); }
}

export function activate(context: vscode.ExtensionContext) {
    const output = vscode.window.createOutputChannel("T/T++");
    let active: Engine | undefined;
    const savedReport = context.workspaceState.get<string>("apiTester.lastReport");
    let lastReport: vscode.Uri | undefined = savedReport ? vscode.Uri.file(savedReport) : undefined;
    const sidebar = new TesterSidebar();
    context.subscriptions.push(output, sidebar,
        vscode.window.registerTreeDataProvider("apiTester.sidebar", sidebar));

    async function chooseFile(title: string, extensions: string[]): Promise<vscode.Uri | undefined> {
        const files = await vscode.window.showOpenDialog({
            title, canSelectMany: false, filters: { "Supported files": extensions }
        });
        return files?.[0];
    }

    type Job = { root: string; args: string[]; python: string };
    // Save only invocation details. Each execution gets a new output directory.
    // Detection and inspection must not replace the last test.
    const remembered = context.workspaceState.get<Job>("apiTester.lastTest");
    let last: Job | undefined = remembered &&
        typeof remembered.root === "string" && typeof remembered.python === "string" &&
        Array.isArray(remembered.args) && remembered.args.every(a => typeof a === "string") &&
        ["scan", "local", "replay"].includes(remembered.args[0]) ? remembered : undefined;
    let detected: { root: string; paths: string[]; ports: string[]; specs: string[]; python: string } | undefined;

    async function run(kind: "detect" | "scan" | "inspect" | "replay" | "local" | "again" | "setup") {
        if (!vscode.workspace.isTrusted || active) {
            void vscode.window.showWarningMessage(active ? "A check is running. Cancel it or wait for completion."
                : "Trust the tester workspace before running checks.");
            return;
        }
        if (kind === "again") {
            if (last) await execute(last);
            else void vscode.window.showInformationMessage("Run a local API check, scan or saved-plan replay first.");
            return;
        }
        if (kind === "setup") {
            const project = detected;
            if (!project) {
                void vscode.window.showInformationMessage("Detect a project first. Then start its API server before scanning.");
                return;
            }
            const baseUrl = await vscode.window.showInputBox({
                title: "Address of the running API server",
                prompt: "For example http://127.0.0.1:8000. The server must already be running.",
                validateInput: value => {
                    try {
                        const url = new URL(value.trim());
                        return ["http:", "https:"].includes(url.protocol) && !url.username && !url.password &&
                            url.pathname === "/" && !url.search && !url.hash
                            ? undefined : "Enter an HTTP(S) server address without a path or credentials.";
                    } catch { return "Enter an HTTP(S) server address, such as http://127.0.0.1:8000."; }
                }
            });
            if (!baseUrl) return;
            const specOptions = [
                ...project.specs.map(name => ({label: name, description: "Detected in the project", value: path.join(project.root, name)})),
                {label: "Choose an OpenAPI file", description: "Browse for JSON or YAML", value: "__file__"},
                {label: "Enter an OpenAPI URL", description: "Must be on the same server", value: "__url__"}
            ];
            const specChoice = await vscode.window.showQuickPick(specOptions, {title: "Choose the API description"});
            if (!specChoice) return;
            let spec = specChoice.value;
            if (spec === "__file__") spec = (await chooseFile("Choose an OpenAPI description", ["yaml", "yml", "json"]))?.fsPath ?? "";
            if (spec === "__url__") spec = await vscode.window.showInputBox({
                title: "OpenAPI URL on the selected server", prompt: "For example http://127.0.0.1:8000/openapi.json"
            }) ?? "";
            if (!spec) return;
            let choices: string[] | undefined;
            const available = project.paths.filter(p => p !== "/");
            if (available.length) {
                choices = await vscode.window.showQuickPick(available, {
                    canPickMany: true, title: "Choose GET route prefixes to test",
                    placeHolder: "Select up to 20. Each prefix also permits its child paths."
                });
            } else {
                const manual = await vscode.window.showInputBox({
                    title: "GET paths from your API description",
                    prompt: "Enter fixed paths separated by commas, for example /health, /items. / alone is not supported here."
                });
                if (manual) choices = manual.split(",").map(p => p.trim()).filter(Boolean);
            }
            if (!choices?.length) return;
            if (choices.length > 20) {
                void vscode.window.showWarningMessage("Select no more than 20 route prefixes.");
                return;
            }
            const approved = await vscode.window.showWarningMessage(
                "Confirm you are authorized to test " + baseUrl.trim(),
                {modal: true, detail: "GET requests may be sent to " + choices.join(", ") +
                    " and their child paths. Start the server yourself and use test data."},
                "Authorize and create settings"
            );
            if (approved !== "Authorize and create settings") return;
            const settingsFile = path.join(context.globalStorageUri.fsPath, "settings", randomUUID() + ".yaml");
            await execute({root: project.root, python: project.python,
                args: ["prepare-settings", "--spec", spec, "--base-url", baseUrl.trim(),
                    ...choices.flatMap(p => ["--allow-get", p]), "--output", settingsFile, "--confirm-authorized"]});
            return;
        }
        if (kind === "local") {
            const project = detected;
            if (!project?.paths.length) {
                void vscode.window.showInformationMessage("Detect a folder with literal GET routes first. See Output for file checks.");
                return;
            }
            const port = await vscode.window.showInputBox({
                title: "Port of your running local HTTP server",
                prompt: "Example: 8000. " + project.ports.join(", "),
                validateInput: value => /^\d{1,5}$/.test(value) && +value > 0 && +value <= 65535
                    ? undefined : "Enter a port from 1 to 65535."
            });
            if (!port) return;
            const choices = await vscode.window.showQuickPick(project.paths, {
                canPickMany: true, title: "Allow GET requests to http://127.0.0.1:" + port,
                placeHolder: "Select up to 20 routes you own and know are safe to repeat. Up to two requests each."
            });
            if (!choices?.length) return;
            if (choices.length > 20) {
                void vscode.window.showWarningMessage("Select up to 20 routes.");
                return;
            }
            await execute({ root: project.root, python: project.python,
                args: ["local", project.root, "--port", port, ...choices.flatMap(p => ["--allow-get", p])] });
            return;
        }
        const folders = vscode.workspace.workspaceFolders;
        let root: string | undefined;
        let imported = false;
        if (kind === "detect") {
            const choice = await vscode.window.showQuickPick([
                { label: "Project folder", description: "Inspect files already on this computer" },
                { label: "ZIP file", description: "Inspect a safe local copy of an archive" },
                { label: "GitHub repository", description: "Import a public repository's default branch" }
            ], { title: "Choose a project source", placeHolder: "Select a folder, ZIP or GitHub link" });
            if (!choice) return;
            if (choice.label === "Project folder") {
                const picked = await vscode.window.showOpenDialog({
                    title: "Choose a project folder", canSelectFiles: false, canSelectFolders: true,
                    canSelectMany: false, defaultUri: folders?.[0]?.uri, openLabel: "Detect project"
                });
                root = picked?.[0]?.fsPath;
            } else if (choice.label === "ZIP file") {
                root = (await chooseFile("Choose a project ZIP file", ["zip"]))?.fsPath;
                imported = true;
            } else {
                root = await vscode.window.showInputBox({
                    title: "Public GitHub repository",
                    prompt: "Paste the repository link, for example https://github.com/owner/project",
                    validateInput: value => /^https:\/\/github\.com\/[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+\/?$/i.test(value.trim())
                        ? undefined : "Enter an HTTPS GitHub repository root link."
                });
                root = root?.trim();
                imported = true;
            }
            if (!root) return;
        } else {
            root = detected?.root ?? (folders && folders.length > 1
                ? await vscode.window.showWorkspaceFolderPick({ placeHolder: "Choose the project to describe" })
                : folders?.[0])?.uri.fsPath;
            if (!root) return;
        }
        const base = folders?.find(f => f.uri.fsPath === root) ?? folders?.[0];
        let python = vscode.workspace.getConfiguration("apiTester", base?.uri).get<string>("pythonPath", "python");
        if (base && !path.isAbsolute(python) && /[\\/]/.test(python)) {
            python = path.resolve(base.uri.fsPath, python);
        }
        const args: string[] = [kind];
        if (kind === "detect") {
            args.push(root);
            if (imported) args.push("--projects-dir", path.join(context.globalStorageUri.fsPath, "projects"));
        } else {
            const config = await chooseFile(kind === "inspect" ? "Select OpenAPI description" : "Select reviewed scan settings",
                ["yaml", "yml", "json"]);
            if (!config) return;
            if (kind === "inspect") args.push(config.fsPath);
            else args.push("--config", config.fsPath, "--project", root);
            if (kind === "replay") {
                const plan = await chooseFile("Select saved test plan", ["json"]);
                if (!plan) return;
                args.push("--plan", plan.fsPath);
            }
        }
        await execute({root, python, args});
    }

    async function execute(job: Job) {
        if (active) {
            void vscode.window.showWarningMessage("A check is already running.");
            return;
        }
        const { root, python } = job;
        const args = [...job.args];
        const kind = args[0];
        const reportDir = path.join(context.globalStorageUri.fsPath, "reports", randomUUID());
        if (["scan", "local", "replay"].includes(kind)) args.push("--output", reportDir, "--progress");
        if (kind === "detect") detected = undefined;
        if (["scan", "local", "replay"].includes(kind)) {
            last = { root, python, args: [...job.args] };
            await context.workspaceState.update("apiTester.lastTest", last);
        }
        output.show(true);
        output.appendLine("\n" + new Date().toLocaleTimeString() + " | " + kind + " | " + root);
        sidebar.refresh("Running " + kind);
        await vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification, title: "T/T++: " + kind, cancellable: true
        }, async (_progress, token) => {
            let pending = "";
            const engine = startEngine(python, args, context.extensionPath, text => {
                pending += text;
                if (kind === "detect") return;
                output.append(text);
                const lines = pending.split("\n");
                pending = lines.pop() ?? "";
                for (const line of lines) {
                    const match = line.match(/^\[(\d+\/\d+)\]/);
                    if (match) sidebar.refresh("Running " + match[1]);
                }
            }, text => output.append(text));
            active = engine;
            const subscription = token.onCancellationRequested(() => engine.child.kill());
            try {
                const code = await engine.finished;
                if (token.isCancellationRequested || engine.child.killed) {
                    output.appendLine("Cancelled. Use Run again to retry.");
                    return;
                }
                if (kind === "detect" && code === 0) {
                    const data = JSON.parse(pending);
                    if (!Array.isArray(data.local_get_paths)) throw Error("Update the tester engine to 0.4.0.");
                    const projectRoot = typeof data.project_root === "string" ? data.project_root : root;
                    detected = {root: projectRoot, python, paths: data.local_get_paths, ports: data.port_hints,
                        specs: Array.isArray(data.openapi) ? data.openapi : []};
                    const facts = [data.summary, data.files_read + " files read",
                        data.source_kind === "zip" || data.source_kind === "github"
                            ? "Imported copy: " + projectRoot + ". Skipped dependency or environment entries: " + data.import_skipped : "",
                        ...["languages", "frameworks", "libraries", "services", "entry_points", "port_hints",
                            "start_hints", "access_hints", "openapi", "settings"].filter(key => data[key].length)
                            .map(key => key.replace(/_/g, " ") + ": " + data[key].join(", ")),
                        "\nFile checks passed (no code executed)",
                        ...Object.entries(data.file_checks).map(([key, value]) => key + ": " + value),
                        ...data.parse_issues.map((issue: string) => "Could not parse " + issue),
                        "\n" + data.routes.length + " route declarations (unverified)",
                        ...data.routes.map((r: {method:string; path:string; file:string; inputs:string[]}) =>
                            r.method + " " + r.path + "   " + r.file + "   " + r.inputs.join(", ")),
                        ...data.warnings, detected.paths.length
                            ? "Start your server, then choose Set up a scan or Check local API."
                            : "No literal GET routes detected. No HTTP tests ran."];
                    output.appendLine(facts.join("\n"));
                    sidebar.refresh(data.name + " | " + data.routes.length + " routes");
                    return;
                }
                if (kind === "detect") output.appendLine(pending);
                output.appendLine("Process exited with code " + code);
                if (kind === "prepare-settings" && code === 0) {
                    const settingsFile = args[args.indexOf("--output") + 1];
                    sidebar.refresh("Settings ready");
                    void vscode.window.showInformationMessage("GET scan settings created. Review the output or run the scan.",
                        "Run scan", "Open settings").then(choice => {
                        if (choice === "Run scan") void execute({root, python,
                            args: ["scan", "--config", settingsFile, "--project", root]});
                        if (choice === "Open settings") void vscode.workspace.openTextDocument(settingsFile)
                            .then(doc => vscode.window.showTextDocument(doc));
                    });
                } else if (["scan", "local", "replay"].includes(kind)) {
                    const report = vscode.Uri.file(path.join(reportDir, "report.html"));
                    await vscode.workspace.fs.stat(report);
                    lastReport = report;
                    await context.workspaceState.update("apiTester.lastReport", report.fsPath);
                    const status = code === 0 ? "Scan passed" : code === 1 ? "Findings detected" : "Scan incomplete";
                    sidebar.refresh(status);
                    // A notification can stay open indefinitely. It must never hold the process lock.
                    void vscode.window.showInformationMessage(status, "Open Report").then(choice => {
                        if (choice === "Open Report") void vscode.env.openExternal(report);
                    });
                } else if (code !== 0) void vscode.window.showWarningMessage("Check failed. See Output.");
            } catch (error) {
                void vscode.window.showErrorMessage("Check failed. See Output and verify apiTester.pythonPath.");
                output.appendLine(String(error));
            } finally {
                subscription.dispose();
                active = undefined;
                if (sidebar.status.startsWith("Running")) sidebar.refresh("Ready to scan");
            }
        });
    }

    context.subscriptions.push(
        vscode.commands.registerCommand("apiTester.local", () => run("local")),
        vscode.commands.registerCommand("apiTester.again", () => run("again")),
        vscode.commands.registerCommand("apiTester.detect", () => run("detect")),
        vscode.commands.registerCommand("apiTester.setup", () => run("setup")),
        vscode.commands.registerCommand("apiTester.scan", () => run("scan")),
        vscode.commands.registerCommand("apiTester.inspect", () => run("inspect")),
        vscode.commands.registerCommand("apiTester.replay", () => run("replay")),
        vscode.commands.registerCommand("apiTester.report", async () => {
            if (lastReport) await vscode.env.openExternal(lastReport);
            else {
                const report = await chooseFile("Select report HTML", ["html"]);
                if (report) await vscode.env.openExternal(report);
            }
        }),
        vscode.commands.registerCommand("apiTester.cancel", () => { active?.child.kill(); }),
        { dispose: () => { active?.child.kill(); } }
    );
}

export function deactivate() {}
