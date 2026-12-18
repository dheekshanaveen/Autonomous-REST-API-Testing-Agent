"""Check repeatability classification and reset handling."""

from types import SimpleNamespace

from api_tester.data_types import RequestResult, Scenario, Step
from api_tester.repeat_tests import verify
from api_tester.reduce_tests import reduce_case


class FakeRunner:
    def __init__(self, statuses, reset_path=None):
        self.settings = SimpleNamespace(reset_path=reset_path, reset_identity="")
        self.statuses = iter(statuses)
        self.clears = 0

    def clear_sessions(self):
        self.clears += 1

    def send(self, step, variables=None):
        status = next(self.statuses)
        return RequestResult(step.method, step.path, "", {}, None, status, {}, 1)


def contract(method="GET"):
    return Scenario("contract", "Documented response", [
        Step(method, "/items", response_schemas={"200": {"type": "object"}})])


def test_repeatable_and_flaky_failures():
    confirmed = verify(FakeRunner([500, 500]), contract())
    assert confirmed.assessment.outcome == "confirmed"
    assert len(confirmed.runs) == 2
    flaky = verify(FakeRunner([500, 200]), contract())
    assert flaky.assessment.outcome == "flaky"


def test_mutation_requires_reset_to_confirm():
    result = verify(FakeRunner([500]), contract("POST"))
    assert result.assessment.outcome == "inconclusive"
    reset = verify(FakeRunner([204, 500, 204, 500], "/reset"), contract("POST"))
    assert reset.assessment.outcome == "confirmed"


def test_failed_reset_keeps_result_inconclusive():
    result = verify(FakeRunner([503], "/reset"), contract())
    assert result.assessment.category == "reset"
    assert not result.runs


def test_reduction_preserves_the_same_failure():
    class ReductionRunner:
        def __init__(self):
            self.settings = SimpleNamespace(reset_path=None, max_requests=30)
            self.count = 0

        def clear_sessions(self):
            pass

        def send(self, step, variables=None):
            self.count += 1
            status = 500 if step.path == "/bad" else 200
            return RequestResult(step.method, step.path, "", {}, None, status, {}, 1)

    runner = ReductionRunner()
    scenario = Scenario("failure", "No server errors", [
        Step("GET", "/noise"), Step("GET", "/bad", response_schemas={"200": None})])
    case = verify(runner, scenario)
    reduce_case(runner, case)
    assert case.reduced is not None
    assert [step.path for step in case.reduced.steps] == ["/bad"]
    assert case.assessment.signature == "server:500"
