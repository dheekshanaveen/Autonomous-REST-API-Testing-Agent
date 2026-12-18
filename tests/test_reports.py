"""Exercise the complete scan against a real local HTTP server."""

from dataclasses import replace
from pathlib import Path
from threading import Thread
import json

from fixtures.sample_api import make_server
from api_tester.data_types import TestPlan as SavedPlan
from api_tester.plan_tests import build_plan
from api_tester.read_api import inspect_api
from api_tester.repeat_tests import verify
from api_tester.run_requests import RequestRunner
from api_tester.settings import load_settings
from api_tester.write_reports import case_record, write_report

ROOT = Path(__file__).resolve().parents[1]


def scan_fixture(faults, output, saved_plan=None):
    with make_server(0, faults) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            settings = replace(load_settings(ROOT / "fixtures" / "scan_settings.yaml"),
                               base_url=f"http://127.0.0.1:{server.server_port}")
            plan = (SavedPlan.from_dict(json.loads(saved_plan.read_text(encoding="utf-8"))) if saved_plan
                    else build_plan(inspect_api(settings.spec, settings.base_url), settings))
            with RequestRunner(settings) as runner:
                records = [case_record(verify(runner, scenario)) for scenario in plan.scenarios]
            write_report(output, plan, records)
            return records
        finally:
            server.shutdown()
            thread.join(timeout=5)


def test_live_faulty_and_fixed_reports(tmp_path):
    faulty = scan_fixture(True, tmp_path / "faulty")
    fixed = scan_fixture(False, tmp_path / "fixed", tmp_path / "faulty" / "test_plan.json")
    findings = {r["assessment"]["category"] for r in faulty if r["assessment"]["outcome"] == "confirmed"}
    assert findings == {"schema_mismatch", "ownership"}
    assert all(r["assessment"]["outcome"] == "pass" for r in fixed)
    report = json.loads((tmp_path / "faulty" / "report.json").read_text(encoding="utf-8"))
    assert report["cases"]
    assert "Bearer owner-demo" not in (tmp_path / "faulty" / "report.html").read_text(encoding="utf-8")
    assert (tmp_path / "faulty" / "test_plan.json").exists()


def test_html_escapes_evidence(tmp_path):
    from api_tester.data_types import Assessment, Scenario, TestPlan, VerifiedCase
    case = VerifiedCase(Scenario("<script>bad</script>", "rule", []),
                        Assessment("pass", "test", "<img src=x>"), [])
    write_report(tmp_path, TestPlan([], []), [case_record(case)])
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<script>bad</script>" not in html
    assert "&lt;script&gt;" in html
