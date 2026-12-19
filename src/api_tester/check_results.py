"""Evaluate observed responses against documented or configured rules."""

from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from api_tester.data_types import Assessment, RequestResult, Scenario, Step
from api_tester.run_requests import pointer


def assess_contract(step: Step, result: RequestResult) -> Assessment:
    if result.error or result.truncated or result.status is None:
        return Assessment("inconclusive", "execution", result.error or "Response was incomplete.")
    status = result.status
    if status >= 500:
        return Assessment("candidate", "server_error", f"Server returned HTTP {status}.", f"server:{status}")
    schemas = step.response_schemas
    if not schemas:
        return Assessment("inconclusive", "missing_contract", "No response contract is documented.")
    key = next((k for k in (str(status), f"{status // 100}XX", "default") if k in schemas), None)
    if key is None:
        return Assessment("candidate", "status_mismatch", f"HTTP {status} is undocumented.", f"status:{status}")
    schema = schemas[key]
    if schema is None:
        return Assessment("pass", "contract", "Documented status received.")
    try:
        error = next(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(result.response_body), None)
    except (SchemaError, TypeError, ValueError):
        return Assessment("inconclusive", "unsupported_schema", "Response schema could not be validated.")
    if error:
        location = "/" + "/".join(str(part) for part in error.absolute_path)
        signature = f"schema:{location}:{error.validator}"
        return Assessment("candidate", "schema_mismatch",
                          f"Response violates {error.validator} at {location}.", signature)
    return Assessment("pass", "contract", "Response matches the documented contract.")


def assess(scenario: Scenario, results: list[RequestResult]) -> Assessment:
    if len(results) != len(scenario.steps) or any(r.error or r.truncated for r in results):
        return Assessment("inconclusive", "execution", "The scenario did not complete.")
    if scenario.check == "availability" and len(results) == 1:
        status = results[0].status or 0
        if 200 <= status < 300:
            return Assessment("pass", "availability", f"Server responded with HTTP {status}.")
        if status >= 500:
            return Assessment("candidate", "server_error", f"Server returned HTTP {status}.", f"server:{status}")
        return Assessment("inconclusive", "availability",
                          f"HTTP {status}. Check the route, sign-in and required inputs.")
    if scenario.check == "negative":
        if len(results) != 2 or not 200 <= (results[0].status or 0) < 300:
            return Assessment("inconclusive", "control", "The valid control request did not succeed.")
        status = results[-1].status or 0
        if status in scenario.options.get("rejected", []):
            return Assessment("pass", "invalid_input", "Invalid input was rejected as documented.")
        if 200 <= status < 300:
            return Assessment("candidate", "invalid_accepted", "Invalid input was accepted.", f"accepted:{status}")
        if status >= 500:
            return Assessment("candidate", "server_error", f"Invalid input returned HTTP {status}.", f"server:{status}")
        return Assessment("inconclusive", "invalid_input", f"Unexpected rejection status {status}.")
    if scenario.check == "authentication":
        if len(results) != 2 or not 200 <= (results[0].status or 0) < 300:
            return Assessment("inconclusive", "control", "Authenticated control did not succeed.")
        status = results[1].status or 0
        if status in scenario.options.get("denied", [401, 403]):
            return Assessment("pass", "authentication", "Anonymous access was denied.")
        if 200 <= status < 300:
            return Assessment("candidate", "missing_authentication",
                              "A documented protected operation accepted anonymous access.", f"anonymous:{status}")
        return Assessment("inconclusive", "authentication", f"Unexpected anonymous status {status}.")
    if scenario.check == "idempotency":
        if len(results) != 2 or any(not 200 <= (r.status or 0) < 300 for r in results):
            return Assessment("inconclusive", "control", "Both repeated requests must succeed.")
        try:
            first, second = (pointer(r.response_body, scenario.options.get("pointer", "/id")) for r in results)
        except ValueError:
            return Assessment("inconclusive", "idempotency", "Resource identifiers were unavailable.")
        if first is None or second is None:
            return Assessment("inconclusive", "idempotency", "Resource identifiers were empty.")
        if first != second:
            return Assessment("candidate", "idempotency", "Repeated requests created different resources.", "idempotency:distinct")
        return Assessment("pass", "idempotency", "Repeated requests returned the same resource.")
    if scenario.check == "ownership":
        if len(results) != 5 or any(not 200 <= (r.status or 0) < 300 for r in results[:4]):
            return Assessment("inconclusive", "control", "Identity, creation or owner control did not succeed.")
        try:
            identity_path = scenario.options.get("identity_pointer", "/id")
            first = pointer(results[0].response_body, identity_path)
            second = pointer(results[1].response_body, identity_path)
            created = pointer(results[2].response_body, scenario.options.get("created_pointer", "/id"))
            resource_path = scenario.options.get("resource_pointer", "/id")
            owner_resource = pointer(results[3].response_body, resource_path)
        except ValueError:
            return Assessment("inconclusive", "control", "Identity or resource evidence is missing.")
        if first is None or second is None or first == second or created is None or owner_resource != created:
            return Assessment("inconclusive", "control", "Distinct identities and the owned resource could not be established.")
        outsider = results[4]
        try:
            exposed = pointer(outsider.response_body, resource_path) == created
        except ValueError:
            exposed = False
        if exposed:
            return Assessment("candidate", "ownership",
                              "The other identity received the owner's resource.", "ownership:resource_exposed")
        if outsider.status in scenario.options.get("denied", [403, 404]):
            return Assessment("pass", "ownership", "The other identity was denied access.")
        return Assessment("inconclusive", "ownership", "The response did not establish access or the expected denial.")
    if scenario.check == "assertions":
        for assertion in scenario.options.get("assertions", []):
            try:
                index = int(assertion["step"])
                result = results[index]
                if "statuses" in assertion and result.status not in assertion["statuses"]:
                    return Assessment("candidate", "rule", "A configured status rule failed.", f"rule:{index}:status")
                if "pointer" in assertion:
                    actual = pointer(result.response_body, assertion["pointer"])
                    expected = assertion.get("value")
                    if "equals_step" in assertion:
                        expected = pointer(results[int(assertion["equals_step"])].response_body,
                                           assertion.get("equals_pointer", assertion["pointer"]))
                    if actual != expected:
                        return Assessment("candidate", "rule", "A configured value rule failed.",
                                          f"rule:{index}:{assertion['pointer']}")
            except (KeyError, IndexError, ValueError, TypeError):
                return Assessment("inconclusive", "rule", "A configured assertion could not be evaluated.")
        if not scenario.options.get("assertions"):
            return Assessment("inconclusive", "rule", "No assertions were configured.")
        return Assessment("pass", "rule", "Configured assertions passed.")
    if scenario.check != "contract" or not results:
        return Assessment("inconclusive", "unsupported_check", "No supported check for this scenario.")
    return assess_contract(scenario.steps[-1], results[-1])
