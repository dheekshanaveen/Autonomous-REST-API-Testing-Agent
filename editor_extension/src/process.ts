import { spawn, ChildProcessWithoutNullStreams } from "node:child_process";

export type Engine = {
    child: ChildProcessWithoutNullStreams;
    finished: Promise<number>;
};

export function startEngine(python: string, args: string[], cwd: string,
    output: (text: string) => void, errors = output): Engine {
    const child = spawn(python, ["-I", "-m", "api_tester", ...args], {
        cwd, shell: false, windowsHide: true, env: { ...process.env, PYTHONUTF8: "1" }
    });
    const finished = new Promise<number>((resolve, reject) => {
        child.stdout.on("data", chunk => output(chunk.toString()));
        child.stderr.on("data", chunk => errors(chunk.toString()));
        child.once("error", reject);
        child.once("close", code => resolve(code ?? 2));
    });
    return { child, finished };
}
