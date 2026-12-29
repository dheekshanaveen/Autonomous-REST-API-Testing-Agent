# Autonomous REST API Testing Agent

## The build decision

Create a new GitHub repository and start with a clean folder. Keep the old repository unchanged as a reference. Its API workflow demonstrates useful ideas, including real HTTP requests, configured ownership checks, response validation, replay and reports. Review individual pieces before reusing them.

Build one local Python testing engine. It generates and executes test scenarios, evaluates the results, verifies possible findings and produces the final report. Give it three ways to use it.

1. A command line works from any editor or terminal.
2. A local browser dashboard starts scans and opens reports from any editor.
3. A small VS Code extension starts the same engine and opens its findings inside the editor.

Other editors can use the command line and browser immediately. Each editor that needs a native extension has its own integration requirements. Add further adapters only when a specific editor is requested. The tool runs locally for the first release. Hosting is a later decision.

## What the report contains

- Scan scope, target, start time and operations attempted.
- Confirmed findings with the violated rule, expected and observed behavior, and redacted request and response evidence.
- A replayable scenario and, when possible, a shorter verified reproduction.
- Flaky results, setup failures, unsupported checks and untested operations.
- A possible cause with supporting evidence when available.
- HTML for viewing, JSON for tools and a pytest reproduction for confirmed findings.

The report is the main output. The browser and editor display the same results. A supplied policy or documented contract is needed to judge many business and permission rules. The engine cannot guarantee discovery of every defect.

## Quality checks for the whole product

Each phase must preserve the working behavior from earlier phases. Exercise valid inputs, invalid inputs, unavailable services, missing configuration, cancellation and sensitive data handling where relevant. Record the commands and results.

Before release, run the complete workflow against multiple API shapes and authentication setups. Include a conforming API, known faults, changing IDs and an inconsistent result. Evaluate an independently maintained authorized API when available. Record what could not be tested.

The supported authentication methods, OpenAPI features and checks must be listed in the user guide. Unsupported cases need an explanation in the report. A successful scan means the attempted checks completed within the stated scope.

## Planned files

The initial target is about 38 tracked files, including tests, fixtures, this plan and required packaging files. This is a planning estimate that can change when correctness requires it. Explain any additional file in decision.md. Keep generated reports, environments, caches and build output out of Git.

```text
README.md                     How to install and use the tool
AGENTS.md                     Instructions for the coding agent
decision.md                   Single record of project decisions
.gitignore                    Files Git should leave out
pyproject.toml                Python package and dependencies
src/api_tester/
  __init__.py                 Marks the Python package
  __main__.py                 Supports python -m api_tester
  command_line.py             Commands and scan coordination
  settings.py                 Validates target and scan settings
  data_types.py               Shared scenario and result formats
  read_api.py                 Reads OpenAPI and lists operations
  plan_tests.py               Generates requests and sequences
  run_requests.py             Sends requests and records evidence
  check_results.py            Checks responses against rules
  repeat_tests.py             Replays and classifies findings
  reduce_tests.py             Shortens verified reproductions
  ai_assistant.py             Optional model suggestions
  write_reports.py            Writes HTML, JSON and test exports
  local_dashboard.py          Runs the local browser interface
  dashboard.html              Browser interface
editor_extension/
  package.json                Extension commands and metadata
  package-lock.json           Reproducible extension dependencies
  tsconfig.json               TypeScript settings
  extension.ts                Starts scans and opens reports
  extension.test.ts           Tests extension integration
tests/
  test_command_line.py        Checks the command-line entry point
  test_read_api.py            API description handling
  test_planning.py            Generated cases and sequences
  test_requests.py            HTTP handling and scope
  test_checks.py              Rule evaluation
  test_replay.py              Verification and reduction
  test_reports.py             Reports, dashboard and redaction
fixtures/
  sample_api.py               Local API with selectable faults
  sample_api.yaml             Its OpenAPI description
evaluation/
  evaluate.py                 Measures results against known targets
  targets.json                Declared evaluation expectations
docs/
  STATUS.md                   Progress, checks and limitations
  BUILD_PLAN.md               This roadmap and the phase prompts
```

Add files only for a clear responsibility. Keep standard packaging files where tools require them. Split a module if it becomes hard to understand. Avoid empty modules and duplicate implementations.

## Initial checkpoint

The original foundation checkpoint has been superseded. See STATUS.md for current implementation and verification.

## How to work with Codex

Open the new repository in your editor. Paste the working agreement once, then paste one phase at a time. After each phase, review the explanation, check the recorded results and continue. The coding agent can need several attempts within a phase.

### Working agreement

```text
Build the Autonomous REST API Testing Agent in this new repository. Use the old repository at https://github.com/dheekshanaveen/Autonomous-AI-Testing-Agent-for-REST-APIs only as reference.

Follow the file plan and phases in this roadmap. Prefer clear names that describe what each file does. Keep one Python engine, a local browser interface and a thin editor adapter. Every interface must use the same engine and report format.

Read AGENTS.md, decision.md, docs/STATUS.md and this plan before each phase. Keep decision.md as the single decision record. Record choices affecting behavior, architecture, dependencies, file layout, testing and user experience, including small implementation choices. Include the reason, alternatives, consequences, affected files and verification. Preserve superseded entries.

For each phase, implement the requested behavior, add focused tests for normal and failure paths, run the relevant checks and fix failures. Check integration with completed phases. Explain the main files and one example in simple language. Update docs/STATUS.md with commands, results, limitations and remaining work.

After each working increment, commit the changes you made with a descriptive message and push to the new repository once its URL has been supplied and verified as origin. Stage only the intended files. Never force push, publish secrets, or push to the old repository. If there is no new remote yet, commit locally and report that the push is pending. If a push fails, preserve the commit and report the reason.

Build a maintainable local product with installation, error handling, cancellation, useful reports and documented support limits. Validate behavior on different local APIs and failure conditions. Require an authorized test target, explicit scope and request limits. Redact secrets. Never run scans against public services without authorization. Stop at the requested phase boundary and report test results and limitations.
```

## Development prompts

### Phase 0 — foundation

```text
Create the clean project foundation from the file plan. Add the Python package, pyproject.toml, README, AGENTS.md, .gitignore, decision.md and docs/STATUS.md. Implement the version command and a smoke test. Document local installation. Prepare the editor folder when its implementation begins. Verify the package builds, installs and runs. Record choices and checks, then commit and push if the new remote is verified.
```

### Phase 1 — read the API

```text
Implement settings.py and read_api.py. Accept an OpenAPI JSON or YAML file or an explicitly allowed URL. List operations, inputs, responses, security and supported links. Resolve supported local references with cycle limits. Validate target scope and request budgets. Keep credentials outside tracked files. Design settings for multiple test identities and roles, with explicit unsupported authentication methods.

Add an inspect command. Test valid, malformed and unsupported descriptions, references and different route names. The command must explain input errors and list what it could not interpret. Record decisions and results, then commit and push the verified increment.
```

### Phase 2 — execute requests

```text
Implement run_requests.py and shared result types using httpx. Enforce the allowed origin and paths, including redirects. Support separate user sessions, bearer tokens and API keys through configuration. Add other authentication methods only with documented tests. Support timeouts, cancellation, request limits and redacted traces. Distinguish HTTP responses from network and setup failures. Add a dry run that sends no requests.

Use local server tests for successful responses, rejected scope, redirects, timeouts, expired sessions and budget exhaustion. Check that secrets do not appear in saved traces. Record decisions and results, then commit and push the verified increment.
```

### Phase 3 — generate tests

```text
Implement plan_tests.py for valid requests and bounded invalid inputs from schemas. Cover required fields, types, boundaries, enums, nested values and forbidden extra fields where supported. Evaluate a valid control before judging invalid input behavior. Use a tested Schemathesis or Hypothesis adapter if useful. Save seeds and plans.

Implement response status and schema checks. Test conforming and faulty local APIs, unsupported constraints and reproducibility with the same seed. Record decisions and results, then commit and push the verified increment.
```

### Phase 4 — multi-step scenarios

```text
Extend planning and execution to chain requests using real response values, such as an ID returned by a create request. Use OpenAPI links and documented overrides. Track prerequisites, identities, cleanup and reset methods. Support create, read, update and delete where justified. Mark uncertain dependencies.

Test multiple route names, missing dependencies, changed IDs and cleanup failures. Save enough information to replay the sequence. Record decisions and results, then commit and push the verified increment.
```

### Phase 5 — broader checks

```text
Implement a registry of checks in check_results.py. Cover documented responses, invalid inputs, server errors, authentication, ownership, role permissions, protected fields and sensitive response data when rules and identities are available. Add configurable idempotency and business rules. Make rate and concurrency checks bounded and opt-in.

For each check, define its required inputs, expected rule and evidence. Test a passing control, a known fault and missing policy information. Explain skipped checks. An unexpected status alone cannot establish a security finding. Record decisions and results, then commit and push the verified increment.
```

### Phase 6 — verify findings

```text
Implement repeat_tests.py. Freeze each candidate scenario and its rule. Replay from clean state when a reset is available. Confirm only the same violation in two independent runs. Report inconsistent results as flaky and missing setup or reset as inconclusive where relevant. Preserve evidence on cleanup failure.

Test pass-then-fail, fail-then-pass, timeouts, changed IDs, expired credentials and unavailable reset. Verify saved scenarios can be replayed without regenerating expectations. Record decisions and results, then commit and push the verified increment.
```

### Phase 7 — shorten reproductions

```text
Implement reduce_tests.py. Try removing requests and optional fields while preserving dependencies, identities and the same violation. Reset state between attempts where supported. Limit time and requests. Keep the original evidence and verify the reduced case.

Test a reducible sequence, an essential setup step, an exhausted budget and an unavailable reset. Report whether the result is shorter and verified. Record decisions and results, then commit and push the verified increment.
```

### Phase 8 — optional AI assistance

```text
Implement ai_assistant.py with a provider interface, a fake provider for tests and one configurable real provider. Use structured suggestions for scenarios and possible causes. Validate suggestions before execution and test diagnosis hypotheses. Redact sensitive context before external calls. Record usage and errors.

Test malformed suggestions, provider failure, rejected out-of-scope plans and AI disabled. Keep model credentials out of the repository and reports. Record the provider choice and other decisions, then commit and push the verified increment.
```

### Phase 9 — reports and local dashboard

```text
Implement write_reports.py, local_dashboard.py and dashboard.html. Produce a versioned JSON report, readable HTML report and runnable pytest reproductions. Show findings, evidence, coverage, limitations, flaky results and setup problems. Add replay against a corrected target.

Bind the dashboard to loopback, protect actions against unwanted browser requests and escape displayed evidence. Test report contents, redaction, failed scans and replay. Confirm the browser and CLI show the same results. Record decisions and results, then commit and push the verified increment.
```

### Phase 10 — editor extension

```text
Implement the TypeScript VS Code extension using the shared Python CLI. Add commands to select settings, inspect, scan, cancel and replay. Show progress and open the same report used by the browser. Let users select the installed Python interpreter. Handle process errors and workspace trust.

Test command invocation, cancellation, missing Python and malformed engine output. Document local VSIX installation and compatibility limits. Keep the CLI and browser usable independently. Record decisions and results, then commit and push the verified increment.
```

### Phase 11 — evaluation

```text
Implement evaluation/evaluate.py and targets.json. Measure known findings, missed issues, manually reviewed false positives, coverage, runtime, request count and setup failures. Compare with Schemathesis under matched budgets where applicable. Include AI disabled.

Test the evaluator against declared expectations and unknown ground truth. Add a procedure for independent authorized APIs and record incomplete evaluations. Record decisions and results, then commit and push the verified increment.
```

### Phase 12 — local release

```text
Build and verify the Python package and VSIX. Add reproducible dependency locks and CI where appropriate. Document installation, configuration, scanning, report interpretation and replay. Check a clean installation on available platforms. Record unverified compatibility.

Run the complete automated checks and a local end-to-end scan. Review security, privacy, failure handling and supported coverage. Update decision.md and docs/STATUS.md with evidence and outstanding limitations. Commit and push the verified release candidate. Keep deployment local and do not publish packages automatically.
```

### Phase 13 - local project detection

Summarize the selected folder without executing its code. Show possible routes, inputs, frameworks,
entry points, authentication hints and setup gaps before testing and alongside scan results.
Verify unsupported folders, sample isolation, local detection and live scan/report compatibility.
Keep settings generation and automatic server startup separate.

### Phase 14 - folder checks and repeatable runs

Choose local folders, show results in Output, check supported file formats offline and offer
explicitly selected local GET checks without a spec. Verify repeated runs while notifications
are unanswered, separate reports, changed inputs and non-API folders.

### Phase 15 - project intake and guided setup

Accept local folders, ZIP files and public GitHub repository root links. Inspect source without
executing it; copy ZIP/GitHub contents into separate managed folders and validate archive paths,
entry types and resource limits. Display detected routes, descriptions and setup gaps. Guide users
to review a running target and available OpenAPI document before any scoped requests. Do not claim
that project detection or a successful HTTP connection is a full scan. Exercise repeated imports,
malicious or damaged ZIPs, GitHub failures, extension cancellation and a local scan. Record each
verified increment and any environment limitations.

## Learning prompt

```text
Teach me the phase you just completed. Walk through one actual example using the current file and function names. Explain each important step in simple language, show how data moves between files, and give me three questions to check my understanding. Do not change code.
```

## When a phase fails

```text
Continue the current phase. Read AGENTS.md and docs/STATUS.md, reproduce the failure, identify its cause, fix it and rerun the relevant checks. Explain what happened in simple language. Update the status and commit and push the working result to the verified new repository.
```

## Reference documentation

- [OpenAPI specification](https://spec.openapis.org/oas/latest.html)
- [Schemathesis](https://schemathesis.readthedocs.io/en/stable/)
- [HTTPX timeouts](https://www.python-httpx.org/advanced/timeouts/)
- [VS Code extension host](https://code.visualstudio.com/api/advanced-topics/extension-host)
- [VS Code workspace trust](https://code.visualstudio.com/api/extension-guides/workspace-trust)
- [VS Code extension packaging](https://code.visualstudio.com/api/working-with-extensions/publishing-extension)
