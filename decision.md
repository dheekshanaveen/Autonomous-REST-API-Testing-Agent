# Project decisions

This is the single record of project decisions. Record decisions as they are made, including small choices that affect behavior, structure, dependencies, testing or user experience. Update this file in the same commit as the related work. Keep progress and command results in docs/STATUS.md.

For each new entry, record the choice, reason, alternatives considered, affected files, consequences and verification. Mark proposals as proposed until implemented. If a decision changes, retain the earlier entry and link the replacement to it.

## 001 — Start a clean repository

**Decision**  Use a new Git repository and keep the old API testing project as a reference.

**Reason**  The old project contains several generations of code and duplicate material. A clean tree makes the active code easier to follow.

**Alternative**  Restructure the old repository in place. This would retain its history but carry more cleanup work.

**Effect**  The new repository starts independently. Review old ideas before reusing them.

**Verification**  The new local repository has its own Git history. The old repository was left untouched.

**Files**  README.md, AGENTS.md, docs/BUILD_PLAN.md

## 002 — Use one engine with several interfaces

**Decision**  Build the testing engine in Python, with a CLI, a local browser dashboard and a small TypeScript editor extension.

**Reason**  One engine keeps testing behavior and report contents consistent across interfaces. The CLI and browser can be used with different editors.

**Alternative**  Put the engine inside the VS Code extension. That would tie the engine to that editor.

**Effect**  The editor adapter will invoke the CLI. A native adapter for another editor can be added when needed. The dashboard and extension are planned.

**Files**  src/api_tester/command_line.py and the planned dashboard and editor files

## 003 — Make reports the main output

**Decision**  Produce readable HTML and structured JSON, with replayable tests for confirmed findings.

**Reason**  A developer needs the expected behavior, observed behavior, evidence and a way to reproduce the issue.

**Alternative**  Show only a terminal summary. It would omit the evidence needed for investigation.

**Effect**  Reports will distinguish confirmed findings, inconsistent results, setup failures and untested areas. Implementation is planned.

**Files**  Planned write_reports.py and report tests

## 004 — Begin with OpenAPI and explicit test scope

**Decision**  Read an OpenAPI file or an allowed specification URL. Require a configured target and request limits. Supply test accounts and business rules when needed.

**Reason**  API descriptions provide routes and data contracts. Permissions and business rules can require additional information.

**Alternative**  Guess all rules from observed responses. That can turn existing defects into expected behavior.

**Effect**  Unsupported or unknown rules must be reported. Implementation is planned.

**Files**  Planned settings.py, read_api.py and check_results.py

## 005 — Use a small set of descriptive files

**Decision**  Give each module a clear responsibility and descriptive name. Add a file when it has a distinct purpose.

**Reason**  The project should be understandable by its student maintainers.

**Alternative**  Split every helper into its own file or put everything in one module. Both make navigation harder as the project grows.

**Effect**  The file list in docs/BUILD_PLAN.md is an estimate. Explain additions in this record. Standard packaging files retain their conventional names.

**Files**  docs/BUILD_PLAN.md and the source tree

## 006 — Verify findings through execution

**Decision**  Save scenarios and repeat candidate failures from clean state when a reset is available. Require the same violated rule in independent runs for confirmation.

**Reason**  Network failures, changing data and inconsistent behavior can make an initial result misleading.

**Alternative**  Treat every failed request as a confirmed defect.

**Effect**  Report flaky, inconclusive and setup results separately. The replay and reduction features are planned.

**Files**  Planned repeat_tests.py and reduce_tests.py

## 007 — Use optional AI suggestions

**Decision**  Allow a model to suggest structured scenarios and possible causes. Validate suggestions and test hypotheses using the same engine.

**Reason**  The core must work without model credentials and findings need evidence.

**Alternative**  Let a model decide whether a bug exists. Its explanation alone cannot establish the result.

**Effect**  The provider will be selected during the AI phase. External calls need redacted context. Implementation is planned.

**Files**  Planned ai_assistant.py

## 008 — Use Python packaging and a command-line entry point

**Decision**  Use Python 3.11 or newer, a src package, pyproject.toml, setuptools and pytest for development checks. Expose api-tester and python -m api_tester.

**Reason**  This provides a small installable foundation with a familiar test runner.

**Alternative**  Run loose scripts from the repository root. That makes installation and imports less predictable.

**Effect**  The foundation is implemented. Runtime dependencies will be added when needed.

**Verification**  Two CLI tests passed, the version command returned 0.1.0 and a wheel built successfully. The Windows environment printed a pyreadline cleanup warning after pytest.

**Files**  pyproject.toml, src/api_tester/, tests/test_command_line.py

## 009 — Commit working increments

**Decision**  Commit verified changes in small working increments. Push to the verified new GitHub remote after each increment once its URL is supplied.

**Reason**  The history should show how the project develops and allow recovery.

**Alternative**  Commit only at the end. That would hide useful checkpoints.

**Effect**  Stage intended files, avoid secrets and never force push. If a push fails, preserve the local commit and record the reason. The new remote is still pending.

**Verification**  Local foundation and planning commits exist. No GitHub push has occurred.

**Files**  AGENTS.md, docs/STATUS.md

## 010 — Keep one decision record

**Decision**  Record project decisions in this file as work proceeds. Include small choices that affect implementation or use. Preserve earlier entries when a choice changes.

**Reason**  The student needs to understand why the code looks and behaves as it does.

**Alternative**  Scatter decisions across phase notes. That makes them difficult to find.

**Effect**  AGENTS.md directs the coding agent here. docs/STATUS.md holds progress and verification results.

**Files**  decision.md, AGENTS.md, docs/BUILD_PLAN.md

## 011 — Require evidence for each phase

**Decision**  Define acceptance checks for each phase and test normal, failure and integration paths. Record limitations and untested behavior.

**Reason**  A working demonstration alone does not establish a maintainable product.

**Alternative**  Mark a phase complete when its main example runs. This leaves failures and integration gaps unexamined.

**Effect**  Release readiness requires a clean installation and an end-to-end scan on more than one API shape. No finite test suite guarantees operation on every API.

**Files**  AGENTS.md, docs/BUILD_PLAN.md, docs/STATUS.md

## 012 — Start with documented authentication methods

**Decision**  Plan separate test identities and roles, with bearer tokens and API keys as initial supported methods. Add other methods when their behavior can be tested.

**Reason**  Ownership and permission checks need reliable identities. Explicit support makes setup failures easier to understand.

**Alternative**  Assume one login flow for every API. That would limit the tool to a particular application shape.

**Effect**  The settings and request phases must document supported methods and report unsupported ones. This work remains planned.

**Files**  Planned settings.py, run_requests.py and request tests

## 013 — Read a bounded subset of OpenAPI

**Decision**  Support OpenAPI 3.0 and 3.1 JSON or YAML, with local references and a nesting limit. Allow specification URLs only on the configured API origin.

**Reason**  Bounded parsing keeps malformed or recursive descriptions from consuming unbounded resources.

**Alternative**  Follow arbitrary external references automatically. That would require additional network access and trust rules.

**Effect**  Unsupported references become inspection warnings. The first implementation extracts JSON request and response schemas. Other media types remain a future extension.

**Files**  settings.py, read_api.py, data_types.py, command_line.py and test_read_api.py

**Verification**  Inspection and settings tests cover local references, recursive references, rejected remote origins and required authorization.

## 014 — Publish through the connected GitHub account when possible

**Decision**  Keep the local Git history and push to the supplied new origin after each verified increment. Preserve local commits when authentication fails.

**Reason**  The user wants incremental GitHub history and recoverable checkpoints.

**Alternative**  Leave changes uncommitted until the end.

**Effect**  The new repository was confirmed empty. The connector rejected its first write with HTTP 403. Local Git also could not access the credential store. Push remains pending authentication repair.

**Files**  AGENTS.md, docs/STATUS.md and the local Git configuration

## 015 — Isolate HTTP sessions and bound requests

**Decision**  Use one httpx client per identity. Disable redirects and environment proxy settings by default. Enforce the configured origin, path prefixes, methods, timeout and request count.

**Reason**  Separate cookie jars prevent identity mixing. Bounds make scans predictable.

**Alternative**  Share one client and follow redirects. That can mix cookies or send requests to an unintended destination.

**Effect**  Redirects are returned for inspection. Response bodies are capped at one megabyte. Environment proxies require a future explicit configuration decision.

**Files**  run_requests.py, data_types.py, test_requests.py

**Verification**  Tests cover identity headers, redaction, path rejection, timeouts, cancellation, budgets and redirects.

## 016 — Generate bounded tests and verify evidence

**Decision** Generate valid controls and schema-invalid mutations. Use configured identities for ownership rules. Confirm a violation only when the same signature repeats, with a reset for state-changing scenarios.

**Reason** An unexpected response alone does not establish a reliable defect.

**Effect** Unsupported paths and missing prerequisites are reported. Optional reduction preserves the original evidence and runs within the request budget.

**Files** plan_tests.py, check_results.py, repeat_tests.py, reduce_tests.py

## 017 — Save readable reports and reviewed plans

**Decision** Write JSON, escaped HTML and a frozen plan. Redact sensitive fields and mark changed plans as requiring review before replay.

**Reason** Reports need evidence while saved secrets must not be exposed.

**Effect** A redacted plan cannot be replayed by the CLI until reviewed and restored. The local fixture demonstrates faulty and corrected behavior.

**Files** write_reports.py, command_line.py, fixtures and report tests

## 018 — Keep AI optional

**Decision** Use an explicitly enabled OpenAI-compatible provider for validated request-body variations. Send schema outlines and operation names only. Read credentials from environment variables.

**Reason** Deterministic checks must work without a model. Suggestions require schema validation and inherit the existing request scope.

**Effect** Provider failures are recorded. The AI cannot execute requests or define findings. Review operation names and field names before enabling external sharing.

**Files** ai_assistant.py and test_ai.py

## 019 — Share the scan engine across interfaces

**Decision** Run CLI and dashboard scans through scan_api.py. Bind the dashboard to loopback, check the host and origin, and require a random token for actions.

**Reason** Both interfaces should show the same results and local actions need browser protection.

**Effect** The dashboard supports progress, cancellation and replay. Reports include coverage counts and a generated pytest replay. The browser never receives target credentials.

**Files** scan_api.py, local_dashboard.py, dashboard.html, write_reports.py and dashboard tests

## 020 — Use a small editor adapter

**Decision**  Build a TypeScript VS Code extension that launches the installed Python CLI without a shell. Require a trusted workspace and use the shared HTML report.

**Reason**  The testing logic stays usable from any terminal and the editor integration stays small.

**Effect**  The extension provides inspect, scan, replay, cancel and report commands. The local VSIX builds without publishing. Its npm lock records build dependencies.

**Files**  editor_extension/

## 021 — Expand bounded checks and report setup failures

**Decision**  Add OpenAPI response-body links, configured idempotency checks, nested invalid inputs and valid boundary cases. Record scan metadata, planned operation coverage and possible causes.

**Reason**  Linked requests and explicit policies cover more behavior while keeping evidence reproducible.

**Effect**  Unsupported links and missing controls are reported. Setup failures produce a minimal report without copying configuration. Possible causes remain hypotheses for review.

**Files**  plan_tests.py, check_results.py, run_requests.py, write_reports.py, scan_api.py and their tests

## 022 — Measure declared outcomes

**Decision**  Evaluate against declared local fixtures and support authorized external settings with unknown ground truth. Offer an optional Schemathesis comparison for the public catalog contract with a two-request ceiling per tool.

**Reason** Known expectations make missed and unexpected categories visible. Independent review is needed before calling unexpected findings false positives.

**Effect** The faulty sample produced both declared findings and the corrected sample produced none. The catalog comparison agreed for both targets. Independent third-party evaluation remains outstanding.

**Files** evaluation/, requirements in pyproject.toml and test_evaluation.py

## 023 — Verify a local release

**Decision**  Lock the Windows Python 3.13 development and evaluation environment. Keep the npm lock for the extension. Add Windows and Linux CI checks.

**Reason** Repeatable local builds and automated checks help catch packaging regressions.

**Alternative**  Install unconstrained dependencies for every build. That makes local results harder to reproduce.

**Effect**  The Windows lock is platform-specific. CI installs supported dependencies separately on Linux. The VSIX is local and unpublished. The package remains unlicensed until the owner chooses a license.

**Files**  requirements-lock.txt, .github/workflows/checks.yml, editor extension tests, README.md and docs/STATUS.md

**Verification**  42 Python tests and 3 Node tests passed. A wheel and VSIX were built. The installed wheel scanned both local fixtures successfully. The VSIX installed into an isolated VS Code extension directory. The editor UI and remote CI were not exercised.

## 024 — Add three learning documents

**Decision**  Add PRD.md for product requirements, ASSUMPTIONS.md for prerequisites and limitations, and STEPS.md for the code flow and local commands.

**Reason** The project owner needs a short path from understanding the product to running it.

**Alternative**  Keep all guidance in the longer build plan and README.

**Effect**  The three documents summarize the existing implementation. The detailed decision record and verification status remain in their existing files.

**Files**  PRD.md, ASSUMPTIONS.md, STEPS.md and README.md

**Verification**  Checked the documents against the implemented CLI, settings and local fixtures.

## 025 — Add the named VS Code sidebar

**Decision**  Name the extension AI API Testing by Dheeksha and add an Activity Bar view with scan, report, inspect, replay and cancel actions. Keep the existing extension identifier so installation upgrades it.

**Reason**  The owner wants to find the tool directly in VS Code. Show progress in the sidebar and each completed check in the Output panel or CLI with --progress.

**Alternative**  Keep using the command palette alone.

**Effect**  The Python engine reports check outcomes as it runs. Version 0.2.0 of the engine and extension provide the new interface.

**Files**  editor_extension/, scan_api.py, command_line.py, pyproject.toml and __init__.py

**Verification**  TypeScript compilation and VSIX packaging succeeded. The local VSIX and Python wheel were installed. The sidebar has not been inspected in the VS Code window.

## 026 ? Rename the editor extension (implemented)

**Decision** Replace the display name from decision 025 with API Testing by Dheeksha across the extension listing, Activity Bar label, sidebar, Output channel and progress notification. Release extension version 0.2.1 with its existing identifier and icon.

**Reason** The name describes the API testing scope, retains authorship and fits the editor. AI is optional, so it need not lead the name.

**Alternatives** Testing by Dheeksha is less specific; Mini Project Testing by Dheeksha is longer and describes the academic context rather than the function.

**Consequences** Existing installations upgrade in place. A VS Code window reload may be needed to display the new labels. The Python engine is unchanged.

**Files** editor_extension/package.json, editor_extension/package-lock.json, editor_extension/src/extension.ts, editor_extension/README.md, docs/STATUS.md.

**Verification** npm.cmd test passed all three existing tests, including workspace trust and missing Python paths. npm.cmd run package compiled TypeScript and built the ignored 0.2.1 VSIX. VS Code CLI successfully installed the update after permission to write outside the workspace. Live editor appearance has not been inspected. No new tests were added for this label-only change.

## 027 - Set the interpreter for the repository folder (implemented)

**Decision** Set `apiTester.pythonPath` to `.venv/Scripts/python.exe` in the repository's `.vscode/settings.json`.

**Reason** Opening the repository folder does not apply the interpreter setting in the separate ignored Yoru workspace file. The extension otherwise launches global Python, where `api_tester` is not installed.

**Alternatives** Open the Yoru workspace file, configure a user-wide absolute path, or install the engine into global Python. A folder setting keeps the existing Windows environment scoped to this project without embedding a user-specific path.

**Consequences** This folder requires the installed Windows `.venv`. Other operating systems or differently named environments must override the setting. The separate Yoru workspace retains its absolute interpreter setting.

**Files** .vscode/settings.json, decision.md, docs/STATUS.md. Local scan artifacts remain ignored under reports/.

**Verification** The configured interpreter returned version 0.2.0, including when spawned through Node without a shell as the extension does. The Yoru dry run loaded 10 scenarios. A live bounded local scan completed nine passing checks and one inconclusive missing-body check; live editor interaction remains unverified.

## 028 - Evaluate the authorized lending project with isolated data (implemented)

**Decision** Test the owner's local Agentic Lending System using the existing API engine and FastAPI's generated description. Supplement JSON scanning with local pytest multipart requests and parser checks, all with synthetic data. Keep project-specific scripts, descriptions, settings, credentials and results under ignored `reports/agentic-lending/`.

**Reason** The project has five registered operations, including multipart uploads unsupported by the current JSON runner. Its relative SQLite URL permits an isolated working directory without editing application code or using existing applicant data.

**Alternatives** Scan the existing database, skip upload routes, or implement general source discovery and multipart support in the product. The first risks altering existing data; the second leaves important routes untested; general product changes exceed this evaluation's scope.

**Consequences** The local launcher imports the original application from a test working directory, binds port 14744 on loopback and adds a token-protected reset route affecting only its synthetic database. Original application routes remain unchanged. Capture the real OpenAPI description before adding the harness route, exclude multipart routes from automatic JSON planning, and cover their validation explicitly plus real file uploads separately. Separate script responsibilities are target startup, scan preparation, supplemental tests and combined reporting. Use the installed global target dependencies and tester .venv; no new dependencies. This is a local evaluation, not an implemented general folder/file discovery feature. Runtime credentials and generated evidence stay out of Git.

**Files** decision.md, docs/STATUS.md; ignored reports/agentic-lending/serve_test_app.py, prepare_scan.py, test_lending.py, write_summary.py, README.md and generated artifacts. The lending project source and original database are unchanged.

**Verification** The shared engine completed 38 checks with 99 requests: 36 passes and two KYC failures confirmed across clean resets. The final supplemental suite completed 29 tests: 23 passes and six failures, using 38 bounded HTTP requests. Failed checks include overlapping causes, not six independent bugs. Exact DOB/type/required-field checks, persistence, synthetic OCR/salary/bank uploads, invalid files and an intake/upload/KYC workflow were exercised. Original lending.db SHA-256 matched before/after. Detailed findings, policy observations, limitations and repeat commands are recorded locally and summarized in STATUS.md.

## 029 - Detect a local project before scanning (implemented)

**Decision** Use one bounded Python reader in detect_project.py, Python syntax trees, JavaScript
patterns and local document parsing. Prefer short manifest descriptions and infer features from
route names. Label inputs and launch hints as tentative. Skip nested fixtures, examples, dependencies,
links and hidden files. Limit file count, size and declarations. Avoid copying script bodies,
settings values or credentials. No new dependencies.

**Reason and alternative** Importing projects could run arbitrary startup code. Sending source to
a model would require external access. Local clues work offline but can miss frameworks and
registration prefixes. Including nested samples incorrectly described this tester as a store.

**Effect and files** command_line.py adds detect and optional --project for scan/replay.
scan_api.py and write_reports.py carry a separate project section, including on setup failures.
Standalone project.html and project.json leave the last scan intact. The VS Code adapter offers
a workspace picker, opens the overview directly and includes fresh folder context on scans.
Use isolated Python (-I) to avoid importing a same-named module from a target folder. This needs
an installed engine. Version the engine and extension together at 0.3.0. Configure the user's
apiTester.pythonPath for other workspaces since system Python lacks the package. Keep configuration,
server startup and testing explicit. The dashboard remains unchanged.

**Verification** tests/test_detect_project.py, editor_extension/test/extension.test.cjs,
installed scan and replay, plus static checks of two local projects. See docs/STATUS.md.

## 030 - Folder checks and repeatable scans (implemented)

**Choice and reason** Replace the automatic browser launch from 029 with a folder picker and
a readable Output summary. Keep HTML for live reports and explicit CLI exports. A selected folder
can be outside the workspace, so run isolated Python from the installed extension, resolve
relative interpreters against the workspace, and save reports in extension storage with UUIDs.
Separate stderr from JSON to keep warnings readable. Use a nonblocking completion notification.
Awaiting it previously kept the scan busy after the process ended. Run again stores only session
arguments and reads current files, with one active process and a separate report per scan.

**Scope and alternative** Rather than executing a cloned application or inventing an API contract,
check Python syntax, basic notebook structure and package metadata locally. Show library clues
and parse issues. Allow explicit, reviewed local GET availability checks with a loopback port,
up to 20 selected literal routes rediscovered at execution, no credentials, and at most two
requests per route. Omit response bodies from saved availability evidence. Treat 2xx as reachable,
repeated 5xx as confirmed server errors, other statuses as inconclusive. Keep settings for full
testing. No additional dependencies, automatic model evaluation or model calls.

**Files and checks** detect_project.py, command_line.py, check_results.py, write_reports.py,
extension.ts, process.ts, package versions 0.4.0, both READMEs, the plan and existing detection
and editor tests. See docs/STATUS.md for verification.

## 031 - T/T++ extension identity

The editor display name is T/T++. The Marketplace image uses the selected TraceTick symbol, and the activity bar uses a monochrome checkmark so VS Code can adapt it to themes. The existing extension identifier, configuration keys and Python engine stay unchanged to preserve compatibility. Version 0.4.1 packages these presentation changes. The publisher remains local-api-tools until an owned Marketplace publisher is confirmed. A public release requires publisher access.

Verification is recorded in docs/STATUS.md.

## 032 - Keep the last test available for another run

**Decision** Save the last scan, local API check or explicit saved-plan replay in VS Code workspace state. Folder detection and OpenAPI inspection no longer replace it. Run again starts the Python engine with those invocation details and a new UUID report directory, including after the extension restarts.

**Reason and consequences** A student can inspect a folder between demonstrations without losing the last test. Saving paths and arguments in workspace state keeps the command usable after a restart. Scan regenerates its plan from the current settings and specification. Replay deliberately uses its selected saved plan. Both execute requests again. The service must still be running and stateful tests still need suitable data and reset configuration.

**Verification** Node editor tests cover twelve sequential executions, distinct report paths, detection between tests and restored state after activation. See docs/STATUS.md for current results.

## 033 - Verify repeated scans against a changing server

**Decision** Add an end-to-end test that starts a local HTTP service and runs eight full scans. The server changes from a successful response to a server error after six runs. Each run must contact the service and create a distinct HTML and JSON report. The last two scans must identify the new error.

**Reason and scope** Checking process invocations alone cannot show that real requests occurred or that a report reflects changed behavior. This test covers the Python scan path. The Node tests separately cover editor repetition and persistence. It does not guarantee unlimited runs or reset real applications.

**Files and verification** tests/test_repeat_runs.py, editor_extension/README.md, extension package metadata and docs/STATUS.md. The live test passed with eight independent scans. Release 0.4.2 packages the repeat-run changes.

## 034 - Prepare project folders, ZIP files and public GitHub archives

**Decision and reason** Add a shared Python importer used by `detect`: existing folders are read in
place; ZIP and public GitHub repository-root URLs are unpacked as fresh, isolated copies in a chosen
storage directory. Never import or run project code. Return the prepared root so the same detection,
local checks and later scans can use it. GitHub downloads use bounded HTTP and only GitHub API and
codeload redirects. Only public default-branch repository root links are supported in this increment.

**Archive handling** Validate raw paths including Windows separators, path depth, duplicates,
special files and encryption; cap compressed and expanded sizes and counts; stream extraction; skip
common dependency folders, Git metadata and .env files; clean up failed copies. Successfully imported
copies remain on disk so checks and re-runs can use them. The original ZIP/folder is unchanged.

**Alternatives and consequences** Running a project or installing its dependencies would execute
unreviewed code. Git cloning can inherit local configuration and requires Git; bounded public archive
downloads avoid it but do not support private repositories, non-default branches or Git submodules.
Detection remains best-effort and performs no HTTP API test. Limits may reject very large archives.

**Files and verification** `src/api_tester/import_project.py`, `command_line.py`,
`tests/test_import_project.py`, this record, `docs/BUILD_PLAN.md` and `docs/STATUS.md`.
Focused local tests passed, including ZIP traversal, Windows paths, symlinks, duplicates, damaged or
oversized archives, repeat imports and mocked GitHub redirects. Real GitHub access remains to verify.

## 035 - Select project source in the extension

**Decision and reason** Extend Detect project with a folder, ZIP or GitHub choice. Imported copies
live under extension storage and detection results carry their actual folder into local checks and
scans. The existing folder path remains unchanged. Display skipped archive entries and the copy path.
Never open, install or start the imported project automatically. Preserve the last test and create
a new copy on a new import. The existing trust and one-process checks apply.

**Alternatives and limitations** Separate sidebar commands would duplicate the same workflow.
GitHub accepts only public repository roots and ZIP imports use the engine limits. A copied import is
not automatically refreshed from the source; detect again to import changes. A scan still needs a
running target and reviewed settings. Copies remain in extension storage until removed by the user.

**Files and verification** `editor_extension/src/extension.ts`,
`editor_extension/test/extension.test.cjs`, this record and `docs/STATUS.md`.
All three editor tests passed, including folder, ZIP, GitHub and extracted-root routing with a mock
VS Code API. Real VS Code UI and a real GitHub download still need verification.

## 036 - Guide a reviewed GET scan from a detected project

**Decision and reason** Add Set up a scan to the editor and a shared `prepare-settings` CLI action.
After detection, the user identifies the running API origin, chooses a local OpenAPI file or same-origin
URL and selects up to 20 fixed GET path prefixes. The editor asks for explicit authorization before
creating settings; it can then run a scan or open the settings. No identities, state reset or write
methods are inferred. The engine verifies selected GET paths against the description and never
overwrites an existing settings file. Planner now reports operations outside configured paths as skipped
instead of attempting them. Version the engine and extension 0.5.0.

**Alternatives and limits** An automatic scan based only on guessed routes would invent expected
behavior and could contact an unintended server. A blank unauthorized YAML file would require users to
write all configuration manually. The generated GET settings remain scoped to prefixes (including child
paths), and the description, target, credentials and business rules still require user review. Root
`/`, dynamic paths, write methods and authenticated tests need custom settings. Without OpenAPI, the
existing local availability check remains available. A GitHub/ZIP copy is static and re-importing is
needed to see changes; the target application is never automatically started.

**ZIP usability refinement** Apply expanded-size limits to entries that will actually be extracted,
after validating every entry name and type. Large skipped virtual environments do not block useful
source files. Archives remain subject to download and entry-count limits.

**Files and verification** `prepare_scan.py`, `command_line.py`, `plan_tests.py`, extension source and
metadata, `tests/test_prepare_scan.py`, import and editor tests, READMEs, version files and this record.
The full suite passed 75 tests; after the additional ZIP skip refinement 26 focused tests passed.
Three editor tests passed, and the ZIP-to-configuration-to-live-local-scan test ran twice. A 0.5.0
wheel was installed into the project environment, the isolated CLI inspected a real local ZIP, and the
VSIX was built and installed into an isolated VS Code extension directory. A real GitHub download
failed DNS resolution in the restricted environment; mocked redirect and archive tests passed.
Live VS Code UI interaction and the user's normal extension installation remain to be verified.

## 037 - Verify public GitHub imports and install the local extension

**Verification** After network access was granted, the installed 0.5.0 engine imported and
inspected both the current tester repository and the owner's earlier public API testing repository.
The latter yielded 58 readable files, 10 candidate route declarations and one local OpenAPI document;
these are detection results, not API test outcomes. No repository code was executed. The 0.5.0 VSIX
was installed into the normal VS Code extension directory and its version was confirmed using the
VS Code CLI. A visual editor walkthrough remains unverified; reload the window to activate the update.

**Files** This record and `docs/STATUS.md`. The imported verification copies and generated reports
remain ignored under `.api-tester/` and are not included in Git.
