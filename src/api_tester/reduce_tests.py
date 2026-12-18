"""Shorten a confirmed scenario while preserving its violation."""

from copy import deepcopy

from api_tester.check_results import assess
from api_tester.data_types import Scenario, VerifiedCase
from api_tester.repeat_tests import READ_ONLY, reset_state, verify
from api_tester.run_requests import RequestRunner, run_scenario


def reduce_case(runner: RequestRunner, case: VerifiedCase, max_attempts: int = 20) -> None:
    if case.assessment.outcome != "confirmed":
        case.reduction_note = "Only confirmed findings can be reduced."
        return
    if not runner.settings.reset_path and any(s.method not in READ_ONLY for s in case.scenario.steps):
        case.reduction_note = "A reset is required for state-changing scenarios."
        return
    current = deepcopy(case.scenario)

    def preserves(candidate: Scenario) -> bool:
        if case.reduction_attempts >= max_attempts or runner.count >= runner.settings.max_requests:
            return False
        case.reduction_attempts += 1
        if reset_state(runner):
            return False
        result = assess(candidate, run_scenario(runner, candidate))
        return result.outcome == "candidate" and result.signature == case.assessment.signature

    # Position-sensitive checks depend on their complete control sequence.
    if current.check == "contract":
        index = 0
        while index < len(current.steps) - 1 and case.reduction_attempts < max_attempts:
            candidate = deepcopy(current)
            del candidate.steps[index]
            if preserves(candidate):
                current = candidate
            else:
                index += 1
    for index, step in enumerate(current.steps):
        if not isinstance(step.body, dict):
            continue
        for key in list(step.body):
            if case.reduction_attempts >= max_attempts:
                break
            candidate = deepcopy(current)
            del candidate.steps[index].body[key]
            if preserves(candidate):
                current = candidate
    original_size = (len(case.scenario.steps), sum(len(s.body) for s in case.scenario.steps if isinstance(s.body, dict)))
    current_size = (len(current.steps), sum(len(s.body) for s in current.steps if isinstance(s.body, dict)))
    if current_size < original_size:
        checked = verify(runner, current)
        if checked.assessment.outcome == "confirmed" and checked.assessment.signature == case.assessment.signature:
            case.reduced = current
            case.reduction_note = "Reduced scenario reproduced the same violation."
            return
    case.reduction_note = "No shorter verified scenario within the available budget."
