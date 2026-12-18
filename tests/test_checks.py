"""Check contract and invalid-input assessments."""

from api_tester.check_results import assess, assess_contract
from api_tester.data_types import RequestResult, Scenario, Step


def response(status, body):
    return RequestResult("GET", "/items", "", {}, None, status, body, 1)


def test_contract_pass_mismatch_and_server_error():
    step = Step("GET", "/items", response_schemas={"200": {
        "type": "object", "required": ["price"], "properties": {"price": {"type": "integer"}}}})
    assert assess_contract(step, response(200, {"price": 12})).outcome == "pass"
    assert assess_contract(step, response(200, {"price": "12"})).category == "schema_mismatch"
    assert assess_contract(step, response(404, {})).category == "status_mismatch"
    assert assess_contract(step, response(500, {})).category == "server_error"


def test_negative_requires_a_successful_control():
    step = Step("POST", "/items")
    scenario = Scenario("negative", "Reject invalid input", [step, step], "negative", {"rejected": [422]})
    assert assess(scenario, [response(201, {}), response(422, {})]).outcome == "pass"
    assert assess(scenario, [response(201, {}), response(201, {})]).category == "invalid_accepted"
    assert assess(scenario, [response(401, {}), response(201, {})]).outcome == "inconclusive"


def test_incomplete_response_is_inconclusive():
    result = response(200, {})
    result.truncated = True
    assert assess_contract(Step("GET", "/items"), result).outcome == "inconclusive"


def test_ownership_requires_distinct_identities_and_owner_control():
    steps = [Step("GET", "/me") for _ in range(5)]
    scenario = Scenario("ownership", "Private", steps, "ownership")
    results = [response(200, {"id": "one"}), response(200, {"id": "two"}),
               response(201, {"id": "item"}), response(200, {"id": "item"}),
               response(200, {"id": "item"})]
    assert assess(scenario, results).category == "ownership"
    assert assess(scenario, results).outcome == "candidate"
    results[-1] = response(403, {"error": "denied"})
    assert assess(scenario, results).outcome == "pass"
    results[1] = response(200, {"id": "one"})
    assert assess(scenario, results).outcome == "inconclusive"


def test_authentication_and_custom_assertions():
    steps = [Step("GET", "/items"), Step("GET", "/items")]
    auth = Scenario("auth", "Login required", steps, "authentication")
    assert assess(auth, [response(200, {}), response(200, {})]).category == "missing_authentication"
    custom = Scenario("same", "Stable value", steps, "assertions",
                      {"assertions": [{"step": 1, "pointer": "/name", "equals_step": 0}]})
    assert assess(custom, [response(200, {"name": "a"}), response(200, {"name": "b"})]).outcome == "candidate"

def test_idempotency_checks_resource_identity():
    step = Step("POST", "/items")
    scenario = Scenario("idempotency", "Same key returns same item", [step, step], "idempotency")
    assert assess(scenario, [response(201, {"id": 1}), response(200, {"id": 1})]).outcome == "pass"
    assert assess(scenario, [response(201, {"id": 1}), response(201, {"id": 2})]).category == "idempotency"
    assert assess(scenario, [response(201, {}), response(201, {})]).outcome == "inconclusive"
