# Product requirements

## Product

Autonomous REST API Testing Agent

## Problem

Developers need to check whether an API behaves as documented and whether users can access only the data they are allowed to see. Manually preparing requests and repeating failures takes time.

## Goal

Provide a local tool that generates bounded API tests, runs them against an authorized target and produces a report a developer can review and replay.

## Users

- Developers testing a local or approved test API.
- Students demonstrating how API tests and evidence work.

## Requirements implemented

- Read OpenAPI 3.0/3.1 JSON or YAML descriptions and list operations.
- Generate valid requests, invalid inputs and selected boundary values from supported schemas.
- Follow supported response-body links and run configured ownership, idempotency and custom assertion scenarios.
- Limit requests to the configured origin, paths, methods, timeouts and request budget.
- Repeat suspected findings. Require a configured reset for confirming state-changing findings.
- Save HTML and JSON reports, a test plan and a pytest replay file.
- Offer a CLI, a loopback browser dashboard and a VS Code extension using the same engine.
- Optionally request AI-generated body variations and validate them before use.
- Evaluate known local faults and compare the public catalog contract with Schemathesis when installed.

## Success criteria

- The faulty sample produces the two declared findings.
- Replaying against the corrected sample passes.
- Reports show evidence, outcomes, skipped checks and scope.
- Python tests, extension tests and local package builds pass.

## Boundaries

The tool cannot guarantee discovery of every defect. Business rules and identities must be supplied when the API description cannot express them. Complex authentication, arbitrary schemas, load testing and independent real-world validation remain limited or unverified. The first release runs locally.
