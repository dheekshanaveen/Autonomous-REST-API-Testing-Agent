"""Write local scan results in JSON and readable HTML."""

from dataclasses import asdict
from html import escape
from pathlib import Path
from typing import Any
import json
from collections import Counter

from api_tester.data_types import TestPlan, VerifiedCase
from api_tester.run_requests import redact, safe_result

POSSIBLE_CAUSES = {
    "schema_mismatch": "The response serializer or the published schema may be out of date.",
    "status_mismatch": "The implementation may return a status missing from the API description.",
    "server_error": "An unhandled server-side error may have occurred.",
    "ownership": "The resource lookup may be missing an ownership check.",
    "missing_authentication": "The route may be missing authentication middleware.",
    "invalid_accepted": "Request validation may be missing or may run after the handler.",
    "idempotency": "The service may not store or reuse the idempotency key.",
    "rule": "The implementation or the configured rule may need review.",
}


def case_record(case: VerifiedCase) -> dict[str, Any]:
    cause = POSSIBLE_CAUSES.get(case.assessment.category) if case.assessment.outcome == "confirmed" else None
    return {"name": case.scenario.name, "rule": case.scenario.rule, "assessment": asdict(case.assessment),
            "possible_cause": cause,
            "requests": [safe_result(result) for result in case.runs[0]] if case.runs else [],
            "replays": [[safe_result(result) for result in run] for run in case.runs[1:]],
            "reduction": {"note": case.reduction_note, "attempts": case.reduction_attempts,
                          "scenario": redact(case.reduced.to_dict()) if case.reduced else None}}


def write_report(output: str | Path, plan: TestPlan, records: list[dict[str, Any]],
                 metadata: dict[str, Any] | None = None) -> Path:
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    completed = {r["name"] for r in records}
    operations = {}
    for scenario in plan.scenarios:
        for method, path in {(s.method, s.path) for s in scenario.steps}:
            entry = operations.setdefault((method, path), {"method": method, "path": path,
                                                            "planned": 0, "completed": 0})
            entry["planned"] += 1
            entry["completed"] += scenario.name in completed
    report = redact({"version": 1, "scan": metadata or {}, "operations": list(operations.values()),
                     "coverage": dict(Counter(r["assessment"]["outcome"] for r in records)),
                     "skipped": plan.skipped, "cases": records})
    (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    original_plan = plan.to_dict()
    saved_plan = redact(original_plan)
    saved_plan["replay_ready"] = saved_plan == original_plan
    if not saved_plan["replay_ready"]:
        saved_plan["replay_note"] = "Sensitive fields were removed. Supply a reviewed plan before replay."
    (folder / "test_plan.json").write_text(json.dumps(saved_plan, indent=2), encoding="utf-8")
    (folder / "test_replay_report.py").write_text(REPLAY_TEST, encoding="utf-8")
    sections = []
    for case in report["cases"]:
        title = escape(str(case["name"]))
        result = escape(str(case["assessment"]["outcome"]))
        reason = escape(str(case["assessment"]["reason"]))
        evidence = escape(json.dumps({"original": case["requests"], "replays": case["replays"],
                                      "reduction": case["reduction"]}, indent=2))
        cause = escape(str(case.get("possible_cause") or ""))
        sections.append(f"<section><h2>{title} — {result}</h2><p>{reason}</p>"
                        f"<p>{'Possible cause — ' + cause if cause else ''}</p>"
                        f"<details><summary>Request evidence</summary><pre>{evidence}</pre></details></section>")
    skipped = escape("\n".join(str(item) for item in report["skipped"])) or "None"
    html = ("<!doctype html><html lang='en'><meta charset='utf-8'><title>API test report</title>"
            "<style>body{font:16px system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}"
            "section{border-top:1px solid #bbb;padding:1rem 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>"
            "<h1>API test report</h1><pre>" + escape(json.dumps(report["scan"], indent=2)) +
            "</pre><p>" + escape(str(report["coverage"])) + "</p>"
            "<details><summary>Operation coverage</summary><pre>" +
            escape(json.dumps(report["operations"], indent=2)) + "</pre></details>" +
            "".join(sections) + f"<h2>Skipped checks</h2><pre>{skipped}</pre></html>")
    (folder / "report.html").write_text(html, encoding="utf-8")
    return folder / "report.html"


def write_setup_report(output: str | Path, error: Exception) -> Path:
    """Record a setup failure without copying potentially sensitive configuration."""
    return write_report(output, TestPlan([], ["Scan setup failed. Check the settings and API description."]),
                        [], {"setup_error": type(error).__name__})


REPLAY_TEST = '''"""Run with API_TESTER_CONFIG pointing to an authorized target settings file."""
import json
import os
from pathlib import Path

import pytest

from api_tester.data_types import TestPlan
from api_tester.repeat_tests import verify
from api_tester.run_requests import RequestRunner
from api_tester.settings import load_settings


def test_saved_api_plan():
    config = os.environ.get("API_TESTER_CONFIG")
    if not config:
        pytest.skip("Set API_TESTER_CONFIG to replay this report.")
    saved = json.loads(Path(__file__).with_name("test_plan.json").read_text(encoding="utf-8"))
    if saved.get("replay_ready") is False:
        pytest.fail("Review and restore redacted plan fields before replay.")
    plan = TestPlan.from_dict(saved)
    assert plan.scenarios, "No scenarios to replay."
    with RequestRunner(load_settings(config)) as runner:
        for scenario in plan.scenarios:
            result = verify(runner, scenario)
            assert result.assessment.outcome == "pass", (
                f"{scenario.name}: {result.assessment.outcome} — {result.assessment.reason}"
            )
'''
