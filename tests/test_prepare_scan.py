"""Exercise guided settings with explicit scope and a live local scan."""

import json
from pathlib import Path
from threading import Thread
import zipfile

import pytest
import yaml

from api_tester.command_line import main
from api_tester.detect_project import detect_project
from api_tester.import_project import prepare_project
from api_tester.plan_tests import build_plan
from api_tester.prepare_scan import prepare_scan
from api_tester.read_api import inspect_api
from api_tester.settings import load_settings


SPEC = """openapi: 3.0.0
info: {title: Example, version: '1'}
paths:
  /health:
    get: {operationId: health, responses: {'200': {description: ok}}}
  /other:
    get: {operationId: other, responses: {'200': {description: ok}}}
"""


def test_settings_generated_only_for_selected_gets(tmp_path):
    spec = tmp_path / "api.yaml"
    spec.write_text(SPEC, encoding="utf-8")
    dest = tmp_path / "settings.yaml"
    result = prepare_scan(str(spec), "http://127.0.0.1:8000/", ["/health"], str(dest))
    assert result["allowed_paths"] == ["/health"]
    data = yaml.safe_load(dest.read_text())
    assert data["authorized"] is True and data["methods"] == ["GET"]
    assert not data.get("identities") and not data.get("reset_path")
    settings = load_settings(dest)
    plan = build_plan(inspect_api(str(spec)), settings)
    assert any(s.name.startswith("health") for s in plan.scenarios)
    assert any("other: path outside configured scope" in reason for reason in plan.skipped)
    with pytest.raises(FileExistsError):
        prepare_scan(str(spec), "http://127.0.0.1:8000", ["/health"], str(dest))


@pytest.mark.parametrize("base,paths", [("http://127.0.0.1:8000/path", ["/health"]),
                                        ("http://user:pass@localhost", ["/health"]),
                                        ("http://localhost:bad", ["/health"]),
                                        ("http://localhost", ["/"]),
                                        ("http://localhost", ["/missing"]),
                                        ("http://localhost", ["/health/../other"])])
def test_reject_unreviewed_scope(tmp_path, base, paths):
    spec = tmp_path / "api.yaml"
    spec.write_text(SPEC, encoding="utf-8")
    target = tmp_path / "settings.yaml"
    with pytest.raises(ValueError):
        prepare_scan(str(spec), base, paths, str(target))
    assert not target.exists()


def test_cli_requires_explicit_authorization(tmp_path, monkeypatch):
    spec = tmp_path / "api.yaml"
    spec.write_text(SPEC, encoding="utf-8")
    target = tmp_path / "settings.yaml"
    args = ["api-tester", "prepare-settings", "--spec", str(spec), "--base-url", "http://localhost:8000",
            "--allow-get", "/health", "--output", str(target)]
    monkeypatch.setattr("sys.argv", args)
    with pytest.raises(SystemExit):
        main()
    assert not target.exists()
    monkeypatch.setattr("sys.argv", args + ["--confirm-authorized"])
    assert main() == 0
    assert target.exists()


def test_zip_to_settings_to_fresh_live_scans(tmp_path, monkeypatch):
    from fixtures.sample_api import make_server

    fixture = Path(__file__).resolve().parents[1] / "fixtures"
    archive = tmp_path / "shop.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.write(fixture / "sample_api.yaml", "shop/api.yaml")
        zf.write(fixture / "sample_api.py", "shop/sample_api.py")
    prepared = prepare_project(str(archive), tmp_path / "copies")
    root = Path(prepared["root"])
    detected = detect_project(root)
    assert detected["openapi"] == ["api.yaml"]
    with make_server(0, False) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            config = tmp_path / "settings.yaml"
            prepare_scan(str(root / "api.yaml"), f"http://127.0.0.1:{server.server_port}", ["/catalog"], str(config))
            for index in range(2):
                report = tmp_path / f"report-{index}"
                monkeypatch.setattr("sys.argv", ["api-tester", "scan", "--config", str(config),
                                                "--project", str(root), "--output", str(report)])
                assert main() == 0
                data = json.loads((report / "report.json").read_text())
                assert data["coverage"].get("pass", 0) > 0
                assert all(case["name"].startswith("catalog") for case in data["cases"])
            assert archive.exists()
        finally:
            server.shutdown()
            worker.join(timeout=5)
