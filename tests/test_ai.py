from api_tester.ai_assistant import add_suggestions, schema_outline
from api_tester.plan_tests import build_plan
from api_tester.read_api import inspect_api
from api_tester.settings import load_settings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_suggestions_are_validated_and_context_has_no_examples():
    settings = load_settings(ROOT / "fixtures/scan_settings.yaml")
    description = inspect_api(settings.spec, settings.base_url)
    plan = build_plan(description, settings)
    operation = next(op for op in description.operations if op.body_schema and
                     any(s.name == f"{op.name} contract" for s in plan.scenarios))

    class FakeProvider:
        def suggest(self, context):
            assert "example" not in schema_outline({"type": "string", "example": "secret"})
            return {"suggestions": [{"operation": "unknown", "body": {}},
                                    {"operation": operation.name, "body": None}]}

    before = len(plan.scenarios)
    add_suggestions(plan, description, FakeProvider())
    assert len(plan.scenarios) == before


def test_provider_failure_is_reported():
    settings = load_settings(ROOT / "fixtures/scan_settings.yaml")
    description = inspect_api(settings.spec, settings.base_url)
    plan = build_plan(description, settings)

    class BrokenProvider:
        def suggest(self, context):
            raise ValueError("bad response")

    add_suggestions(plan, description, BrokenProvider())
    assert "unavailable" in plan.skipped[-1]


def test_valid_suggestion_inherits_the_scoped_control():
    settings = load_settings(ROOT / "fixtures/scan_settings.yaml")
    description = inspect_api(settings.spec, settings.base_url)
    plan = build_plan(description, settings)

    class FakeProvider:
        def suggest(self, context):
            return {"suggestions": [{"operation": "createItem", "body": {"name": "sample"}}]}

    add_suggestions(plan, description, FakeProvider())
    scenario = plan.scenarios[-1]
    assert scenario.steps[0].body == {"name": "sample"}
    assert scenario.steps[0].identity == "owner"
