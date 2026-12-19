"""Run a prepared plan for the CLI and local interfaces."""

from collections.abc import Callable
from pathlib import Path
from threading import Event
from datetime import datetime, timezone
from time import monotonic

from api_tester.data_types import TestPlan
from api_tester.reduce_tests import reduce_case
from api_tester.repeat_tests import verify
from api_tester.run_requests import RequestRunner
from api_tester.settings import Settings
from api_tester.write_reports import case_record, write_report


def run_plan(settings: Settings, plan: TestPlan, output: str | Path, minimize: bool = False,
             cancel: Event | None = None, progress: Callable[[int, int], None] | None = None,
             on_case: Callable[[str, str], None] | None = None,
             project: dict | None = None) -> tuple[int, Path]:
    records = []
    started = datetime.now(timezone.utc).isoformat()
    clock = monotonic()
    cancel = cancel or Event()
    with RequestRunner(settings, cancel) as runner:
        for scenario in plan.scenarios:
            if cancel.is_set():
                break
            case = verify(runner, scenario)
            if minimize and not cancel.is_set():
                reduce_case(runner, case)
            records.append(case_record(case))
            if on_case:
                on_case(scenario.name, case.assessment.outcome)
            if progress:
                progress(len(records), len(plan.scenarios))
    if cancel.is_set():
        plan.skipped.append("Scan cancelled before all checks completed.")
    report = write_report(output, plan, records, {
        "target": settings.base_url, "allowed_paths": settings.allowed_paths,
        "methods": settings.methods, "started_utc": started,
        "seconds": round(monotonic() - clock, 3), "requests": runner.count,
        "scenarios_planned": len(plan.scenarios), "scenarios_completed": len(records)
    }, project=project)
    outcomes = [record["assessment"]["outcome"] for record in records]
    if "confirmed" in outcomes:
        return 1, report
    return (2 if cancel.is_set() or not outcomes or any(x in outcomes for x in ("inconclusive", "flaky")) else 0), report
