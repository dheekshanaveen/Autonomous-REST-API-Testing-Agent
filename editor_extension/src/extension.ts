import * as vscode from "vscode";
import * as path from "node:path";
import { startEngine, Engine } from "./process";

export function activate(context: vscode.ExtensionContext) {
    const output = vscode.window.createOutputChannel("API Tester");
    let active: Engine | undefined;
    let lastReport: vscode.Uri | undefined;
    context.subscriptions.push(output);

    async function chooseFile(title: string, extensions: string[]): Promise<vscode.Uri | undefined> {
        const files = await vscode.window.showOpenDialog({
            title, canSelectMany: false, filters: { "Supported files": extensions }
        });
        return files?.[0];
    }

    async function run(kind: "scan" | "inspect" | "replay") {
        if (!vscode.workspace.isTrusted) {
            void vscode.window.showWarningMessage("Trust this workspace before running API tests.");
            return;
        }
        if (active) {
            void vscode.window.showWarningMessage("An API Tester process is already running.");
            return;
        }
        const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
        if (!root) {
            void vscode.window.showWarningMessage("Open a workspace folder first.");
            return;
        }
        const config = await chooseFile(kind === "inspect" ? "Select OpenAPI description" : "Select scan settings",
            ["yaml", "yml", "json"]);
        if (!config) return;
        const args = kind === "inspect" ? ["inspect", config.fsPath] : [kind, "--config", config.fsPath];
        const reportDir = path.join(root, ".api-tester", "reports", String(Date.now()));
        if (kind === "replay") {
            const plan = await chooseFile("Select saved test plan", ["json"]);
            if (!plan) return;
            args.push("--plan", plan.fsPath);
        }
        if (kind !== "inspect") args.push("--output", reportDir);
        const python = vscode.workspace.getConfiguration("apiTester").get<string>("pythonPath", "python");
        output.show(true);
        output.appendLine("Starting " + kind + "...");
        await vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification, title: "API Tester: " + kind, cancellable: true
        }, async (_progress, token) => {
            const engine = startEngine(python, args, root, text => output.append(text));
            active = engine;
            const subscription = token.onCancellationRequested(() => engine.child.kill());
            try {
                const code = await engine.finished;
                output.appendLine("\nProcess exited with code " + code);
                if (token.isCancellationRequested) return;
                if (kind !== "inspect" && (code === 0 || code === 1 || code === 2)) {
                    const report = vscode.Uri.file(path.join(reportDir, "report.html"));
                    try {
                        await vscode.workspace.fs.stat(report);
                        lastReport = report;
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
            }
        });
    }

    context.subscriptions.push(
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
