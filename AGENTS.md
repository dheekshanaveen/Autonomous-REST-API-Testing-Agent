# Working on this project

Keep one Python engine for the CLI, local dashboard and editor integration. Give each file a clear purpose and use names that explain its job. Add files when they have a distinct responsibility.

Read decision.md, docs/STATUS.md and docs/BUILD_PLAN.md before starting a phase. Implement one working increment at a time, run its relevant checks and record the results in docs/STATUS.md. Explain the important code in plain language.

Keep decision.md as the single record of decisions. Record each choice affecting behavior, architecture, dependencies, file layout, tests or user experience, including small implementation choices. Include the reason, alternatives, consequences, affected files and verification. Distinguish proposals from implemented choices. Preserve earlier entries when a decision changes. Update the record in the same commit as the work.

Treat the build plan as the scope for each phase. Check its acceptance criteria and exercise failure paths before calling a phase complete. Record unsupported behavior and remaining work.

Keep credentials, generated reports, environments and build output out of Git. Restrict API requests to the explicitly authorized target and configured limits. Redact sensitive evidence.

Commit only intended changes after verification. Push working commits to the new repository once its remote URL has been provided and verified. Never force push or push to the old repository.
