import * as vscode from "vscode";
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
            ["Run scan", "apiTester.scan", "play"],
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
    const output = vscode.window.createOutputChannel("API Testing by Dheeksha");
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

    async function run(kind: "detect" | "scan" | "inspect" | "replay") {
        if (!vscode.workspace.isTrusted) {
            void vscode.window.showWarningMessage("Trust this workspace before running API tests.");
            return;
        }
        if (active) {
            void vscode.window.showWarningMessage("An API Tester process is already running.");
            return;
        }
        const folders = vscode.workspace.workspaceFolders;
        const folder = folders && folders.length > 1
            ? await vscode.window.showWorkspaceFolderPick({ placeHolder: "Choose the project to describe" })
            : folders?.[0];
        if (folders?.length && !folder) return;
        const root = folder?.uri.fsPath;
        if (!root) {
            void vscode.window.showWarningMessage("Open a workspace folder first.");
            return;
        }
        const reportDir = path.join(root, ".api-tester", "reports", String(Date.now()));
        const args: string[] = [kind];
        if (kind === "detect") {
            args.push(root, "--output", reportDir);
        } else {
            const config = await chooseFile(kind === "inspect" ? "Select OpenAPI description" : "Select scan settings",
                ["yaml", "yml", "json"]);
            if (!config) return;
            if (kind === "inspect") args.push(config.fsPath);
            else args.push("--config", config.fsPath, "--project", root, "--output", reportDir, "--progress");
        }
        if (kind === "replay") {
            const plan = await chooseFile("Select saved test plan", ["json"]);
            if (!plan) return;
            args.push("--plan", plan.fsPath);
        }
        if (active) return;
        const python = vscode.workspace.getConfiguration("apiTester", folder?.uri).get<string>("pythonPath", "python");
        output.show(true);
        output.appendLine("Starting " + kind + "...");
        sidebar.refresh("Running " + kind);
        await vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification, title: "API Testing by Dheeksha: " + kind, cancellable: true
        }, async (_progress, token) => {
            let pending = "";
            const engine = startEngine(python, args, root, text => {
                output.append(text);
                pending += text;
                const lines = pending.split("\n");
                pending = lines.pop() ?? "";
                for (const line of lines) {
                    const match = line.match(/^\[(\d+\/\d+)\]/);
                    if (match) sidebar.refresh("Running " + match[1]);
                }
            });
            active = engine;
            const subscription = token.onCancellationRequested(() => engine.child.kill());
            try {
                const code = await engine.finished;
                output.appendLine("\nProcess exited with code " + code);
                if (token.isCancellationRequested) return;
                if (kind === "detect" && code === 0) {
                    const overview = vscode.Uri.file(path.join(reportDir, "project.html"));
                    sidebar.refresh("Project overview ready");
                    if (!await vscode.env.openExternal(overview)) output.appendLine(overview.fsPath);
                    return;
                }
                if (kind !== "detect" && kind !== "inspect" && (code === 0 || code === 1 || code === 2)) {
                    const report = vscode.Uri.file(path.join(reportDir, "report.html"));
                    try {
                        await vscode.workspace.fs.stat(report);
                        lastReport = report;
                        await context.workspaceState.update("apiTester.lastReport", report.fsPath);
                        sidebar.refresh(code === 0 ? "Scan passed" :
                            code === 1 ? "Findings detected" : "Scan incomplete");
                        const choice = await vscode.window.showInformationMessage(
                            "API Tester finished. Result code " + code + ".", "Open Report");
                        if (choice === "Open Report") await vscode.env.openExternal(report);
                        return;
                    } catch { /* A failed process may not have produced a report. */ }
                }
                if (code !== 0) void vscode.window.showWarningMessage("API Tester could not complete. See output.");
            } catch (error) {
                void vscode.window.showErrorMessage("Could not start Python. Check apiTester.pythonPath and the installation.");
                output.appendLine(String(error));
            } finally {
                subscription.dispose();
                active = undefined;
                if (sidebar.status.startsWith("Running")) sidebar.refresh("Ready to scan");
            }
        });
    }

    context.subscriptions.push(
        vscode.commands.registerCommand("apiTester.detect", () => run("detect")),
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
