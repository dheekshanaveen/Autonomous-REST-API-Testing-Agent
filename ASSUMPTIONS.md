# Project assumptions

## Target and authorization

- The user owns the API or has permission to test it.
- Tests run against a dedicated local or approved test environment.
- The settings file explicitly enables authorization and defines the target origin, allowed paths, methods and request budget.
- A reset endpoint may erase test data. Enable it only for a dedicated target with `allow_reset: true`.

## API information

- An OpenAPI description is available as a local file or a same-origin URL.
- The description may be incomplete. Unsupported operations are reported or skipped.
- Ownership checks require two distinct configured identities and a known privacy rule.
- Idempotency and business rules require an explicit policy.
- A response that matches a schema does not prove every business rule is correct.

## Environment

- Python 3.11 or newer is installed. Windows Python 3.13 was tested locally.
- Node.js and npm are needed to build the VS Code extension.
- VS Code is optional for CLI and dashboard use.
- Real API credentials belong in environment variables, not committed files.
- AI is optional and disabled by default. Enabling it shares schema outlines with the configured provider.

## Evidence and limits

- A confirmed finding means the same violation repeated under the available controls.
- A passing result covers only the checks attempted.
- Reports can contain application data. Review them before sharing.
- Local fixture results do not establish performance on independently maintained APIs.
