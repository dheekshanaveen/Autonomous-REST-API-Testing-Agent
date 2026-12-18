const test = require("node:test");
const assert = require("node:assert/strict");
const { startEngine } = require("../out/process.js");

test("reports missing Python", async () => {
    const engine = startEngine("api-tester-nonexistent-python-xyz", [], process.cwd(), () => {});
    await assert.rejects(engine.finished);
});

test("passes arguments without a shell", async () => {
    let output = "";
    const engine = startEngine(process.execPath, ["--version"], process.cwd(), text => output += text);
    // The engine inserts -m api_tester, so Node should reject the arguments cleanly.
    assert.notEqual(await engine.finished, 0);
    assert.ok(output.length > 0);
});
