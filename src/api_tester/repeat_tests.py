"""Verify candidate findings with fresh sessions and controlled state."""

from api_tester.check_results import assess
from api_tester.data_types import Assessment, Scenario, Step, VerifiedCase
from api_tester.run_requests import RequestRunner, run_scenario

READ_ONLY = {"GET", "HEAD", "OPTIONS"}


def reset_state(runner: RequestRunner) -> str | None:
    runner.clear_sessions()
    path = runner.settings.reset_path
    if not path:
        return None
    try:
        result = runner.send(Step("POST", path, runner.settings.reset_identity))
    except ValueError as exc:
        return f"Reset could not run. {exc}"
    if result.error or not 200 <= (result.status or 0) < 300:
        return "The configured reset endpoint did not succeed."
    runner.clear_sessions()
    return None


def verify(runner: RequestRunner, scenario: Scenario) -> VerifiedCase:
    problem = reset_state(runner)
    if problem:
        return VerifiedCase(scenario, Assessment("inconclusive", "reset", problem), [])
    first = run_scenario(runner, scenario)
    assessment = assess(scenario, first)
    runs = [first]
    if assessment.outcome != "candidate":
        return VerifiedCase(scenario, assessment, runs)
    if not runner.settings.reset_path and any(step.method.upper() not in READ_ONLY for step in scenario.steps):
        return VerifiedCase(scenario, Assessment("inconclusive", "reset",
            "A clean reset is required to confirm this state-changing scenario."), runs)
    problem = reset_state(runner)
    if problem:
        return VerifiedCase(scenario, Assessment("inconclusive", "reset", problem), runs)
    second = run_scenario(runner, scenario)
    runs.append(second)
    repeated = assess(scenario, second)
    if repeated.outcome == "candidate" and repeated.signature and repeated.signature == assessment.signature:
        return VerifiedCase(scenario, Assessment("confirmed", assessment.category, assessment.reason,
                                                assessment.signature), runs)
    if repeated.outcome == "inconclusive":
        return VerifiedCase(scenario, Assessment("inconclusive", "replay",
            "Replay could not establish the same violation."), runs)
    return VerifiedCase(scenario, Assessment("flaky", "replay",
        "The same violation did not reproduce."), runs)
