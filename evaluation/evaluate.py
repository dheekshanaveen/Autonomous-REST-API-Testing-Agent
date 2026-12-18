"""Measure the scanner against declared local fixtures or authorized settings."""
import argparse
from collections import Counter
from dataclasses import replace
from pathlib import Path
from threading import Thread
from time import monotonic
import json

from api_tester.plan_tests import build_plan
from api_tester.read_api import inspect_api
from api_tester.repeat_tests import verify
from api_tester.run_requests import RequestRunner
from api_tester.settings import load_settings
from api_tester.write_reports import case_record, write_report
from fixtures.sample_api import make_server

ROOT = Path(__file__).resolve().parents[1]


def compare_expected(found: set[str], expected: list[str] | None) -> dict:
    if expected is None:
        return {"ground_truth": "unknown", "missed": None, "unexpected": None}
    return {"ground_truth": "declared", "missed": sorted(set(expected) - found),
            "unexpected": sorted(found - set(expected))}


def measure(settings, output: Path) -> dict:
    started = monotonic()
    description = inspect_api(settings.spec, settings.base_url)
    plan = build_plan(description, settings)
    records = []
    with RequestRunner(settings) as runner:
        for scenario in plan.scenarios:
            records.append(case_record(verify(runner, scenario)))
        requests = runner.count
    write_report(output, plan, records)
    found = {r["assessment"]["category"] for r in records if r["assessment"]["outcome"] == "confirmed"}
    attempted = {(s.method, s.path) for scenario in plan.scenarios for s in scenario.steps}
    return {"found": sorted(found), "requests": requests, "seconds": round(monotonic() - started, 3),
            "operations_in_spec": len(description.operations),
            "operations_in_plan": sum((op.method, op.path) in attempted for op in description.operations),
            "outcomes": dict(Counter(r["assessment"]["outcome"] for r in records)),
            "skipped": plan.skipped}


def schemathesis_catalog(base_url: str) -> dict:
    """Optional one-operation baseline for the authored loopback sample only."""
    try:
        import schemathesis
        from hypothesis import find, settings as hypothesis_settings
        import yaml
        document = yaml.safe_load((ROOT / "fixtures/sample_api.yaml").read_text(encoding="utf-8"))
        schema = schemathesis.openapi.from_dict(document)
        operation = schema["/catalog"]["GET"]
        case = find(operation.as_strategy(), lambda _: True,
                    settings=hypothesis_settings(max_examples=10, derandomize=True, database=None))
        failures = 0
        for _ in range(2):
            response = case.call(base_url=base_url, timeout=5, allow_redirects=False)
            try:
                case.validate_response(response)
            except BaseExceptionGroup:
                failures += 1
        return {"status": "violation" if failures == 2 else "inconsistent" if failures else "pass",
                "requests": 2}
    except Exception as exc:
        return {"status": "unavailable", "reason": type(exc).__name__}


def catalog_comparison(settings) -> dict:
    """Compare the same public GET with a ceiling of two requests per tool."""
    settings = replace(settings, reset_path=None, max_requests=2)
    plan = build_plan(inspect_api(settings.spec, settings.base_url), settings)
    scenario = next(s for s in plan.scenarios if s.name == "catalog contract")
    with RequestRunner(settings) as runner:
        result = verify(runner, scenario)
        count = runner.count
    return {"scope": "GET /catalog response contract", "request_ceiling": 2,
            "engine": {"outcome": result.assessment.outcome, "requests": count},
            "schemathesis": schemathesis_catalog(settings.base_url)}


def evaluate(manifest: Path, output: Path, baseline: bool = False) -> list[dict]:
    targets = json.loads(manifest.read_text(encoding="utf-8"))["targets"]
    results = []
    for index, target in enumerate(targets):
        name = target["name"]
        destination = output / str(index + 1)
        server = None
        thread = None
        try:
            if "fixture_faults" in target:
                server = make_server(0, bool(target["fixture_faults"]))
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                settings = replace(load_settings(ROOT / "fixtures/scan_settings.yaml"),
                                   base_url=f"http://127.0.0.1:{server.server_port}")
            else:
                settings = load_settings(manifest.parent / target["config"])
            if "max_requests" in target:
                settings = replace(settings, max_requests=min(settings.max_requests, int(target["max_requests"])))
            result = measure(settings, destination)
            result.update(compare_expected(set(result["found"]), target.get("expected")))
            result["name"] = name
            result["reviewed_false_positives"] = target.get("reviewed_false_positives")
            if baseline and server:
                result["catalog_comparison"] = catalog_comparison(settings)
            results.append(result)
        except Exception as exc:
            results.append({"name": name, "setup_error": type(exc).__name__})
        finally:
            if server:
                server.shutdown()
                server.server_close()
            if thread:
                thread.join(timeout=5)
    output.mkdir(parents=True, exist_ok=True)
    (output / "evaluation.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "evaluation/targets.json")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/evaluation")
    parser.add_argument("--schemathesis", action="store_true", help="Compare the public sample catalog contract")
    args = parser.parse_args()
    results = evaluate(args.manifest, args.output, args.schemathesis)
    print(json.dumps(results, indent=2))
    failed = any(r.get("setup_error") or r.get("missed") or r.get("unexpected") for r in results)
    if args.schemathesis:
        for result in results:
            comparison = result.get("catalog_comparison")
            if comparison:
                engine = comparison["engine"]["outcome"]
                baseline = comparison["schemathesis"]["status"]
                failed |= (engine, baseline) not in {("confirmed", "violation"), ("pass", "pass")}
    raise SystemExit(1 if failed else 0)
