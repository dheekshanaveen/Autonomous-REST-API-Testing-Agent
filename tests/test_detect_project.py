"""Check local detection independently from live HTTP testing."""

import json

import pytest

from api_tester.command_line import main
from api_tester.detect_project import detect_project
from api_tester.write_reports import write_overview


def test_python_routes_and_exclusions(tmp_path):
    (tmp_path / "main.py").write_text("""
from fastapi import FastAPI, APIRouter
app = FastAPI()
router = APIRouter(prefix="/users")
@router.get("/{uid}")
async def user(uid: int): pass
raise RuntimeError("Never run this application")
""")
    (tmp_path / "other.py").write_text("""
from flask import Flask
app = Flask(__name__)
@app.route('/orders', methods=['POST', 'GET'])
def orders(): pass
""")
    for folder in ["node_modules", ".venv", ".git", "build", "reports", ".api-tester"]:
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "bad.py").write_text("invalid python !!!")
    project = detect_project(tmp_path)
    assert project["files_read"] == 2
    assert project["frameworks"] == ["FastAPI", "Flask"]
    assert project["routes"][0]["path"] == "/users/{uid}"
    assert project["routes"][0]["inputs"] == ["uid"]
    assert {r["method"] for r in project["routes"][1:]} == {"POST", "GET"}
    assert "python -m uvicorn main:app" in project["start_hints"]


def test_express_hints_and_privacy(tmp_path):
    (tmp_path / "app.js").write_text("""
const express = require("express");
const app = express();
app.post(
  "/chat", (req, res) => {
  const { question } = req.body;
});
const PORT = process.env.PORT || 4000;
app.listen(PORT);
""")
    (tmp_path / ".env").write_text("SECRET=private_value")
    (tmp_path / "package.json").write_text('{"scripts":{"start":"echo private_value"}}')
    (tmp_path / "settings.yml").write_text("base_url: http://localhost\nspec: api.json\nauthorized: false\npassword: private_value")
    result = detect_project(tmp_path)
    assert result["routes"][0]["inputs"] == ["question"]
    assert "chat messages" in result["summary"]
    assert result["settings"] == ["settings.yml"]
    assert "4000 (app.js)" in result["port_hints"]
    assert "private_value" not in json.dumps(result)
    assert "npm run start (in .)" in result["start_hints"]


def test_document_and_safe_overview(tmp_path):
    (tmp_path / "api.yaml").write_text("""
openapi: 3.1.0
paths:
  /orders:
    get:
      parameters: [{name: page, in: query}]
      security: [{oauth: []}]
""")
    (tmp_path / "bad.json").write_text('{"openapi":')
    project = detect_project(tmp_path)
    assert project["openapi"] == ["api.yaml"]
    assert project["routes"][0]["inputs"] == ["page"]
    assert project["access_hints"]
    assert any("bad.json" in item for item in project["warnings"])
    project["name"] = "<script>bad()</script>"
    page = write_overview(tmp_path, project).read_text(encoding="utf-8")
    assert "<script>" not in page and "&lt;script&gt;" in page


def test_detect_and_attach_to_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["api-tester", "detect", str(tmp_path)])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["routes"] == []
    monkeypatch.setattr("sys.argv", ["api-tester", "scan", "--project", str(tmp_path),
                                    "--config", str(tmp_path / "missing"), "--output", str(tmp_path)])
    assert main() == 2
    assert "LOCAL PROJECT OVERVIEW" in (tmp_path / "report.html").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "report.json").read_text())["project"]["name"] == tmp_path.name
    with pytest.raises(ValueError):
        detect_project(tmp_path / "report.html")


def test_project_description_takes_priority_over_samples(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\ndescription = "A local API testing tool."')
    (tmp_path / "main.py").write_text('supported = ["FastAPI", "Flask"]')
    sample = tmp_path / "fixtures"
    sample.mkdir()
    (sample / "api.yaml").write_text("openapi: 3.0.0\npaths: {/orders: {get: {}}}")
    result = detect_project(tmp_path)
    assert "local API testing tool" in result["summary"]
    assert not result["frameworks"] and not result["routes"]
    assert detect_project(sample)["routes"][0]["path"] == "/orders"


def test_notebook_and_syntax_without_api(tmp_path):
    (tmp_path / "train.ipynb").write_text(json.dumps({"cells": [
        {"cell_type": "code", "source": ["import torch\n", "raise RuntimeError()"]}]}))
    (tmp_path / "bad.py").write_text("def broken(:")
    result = detect_project(tmp_path)
    assert result["file_checks"]["Notebook structure"] == 1
    assert "torch" in result["libraries"]
    assert "bad.py:1" in result["parse_issues"][0]
    assert result["local_get_paths"] == []


def test_local_without_spec_repeated_and_scoped(tmp_path, monkeypatch):
    from fixtures.sample_api import make_server
    from threading import Thread
    (tmp_path / "server.py").write_text("""
from flask import Flask
app = Flask(__name__)
@app.get('/catalog')
def catalog(): pass
@app.get('/me')
def me(): pass
@app.post('/items')
def add(): pass
""")
    with make_server(0, False) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            args = ["api-tester", "local", str(tmp_path), "--port", str(server.server_port),
                    "--output", str(tmp_path / "reports"), "--allow-get"]
            for path in ("/items", "/missing", "//elsewhere"):
                monkeypatch.setattr("sys.argv", args + [path])
                assert main() == 2
            for i in range(10):
                monkeypatch.setattr("sys.argv", args + ["/catalog"])
                assert main() == 0
                report = json.loads((tmp_path / "reports/report.json").read_text())
                assert report["coverage"] == {"pass": 1}
                assert report["cases"][0]["requests"][0]["response_body"] is None
            monkeypatch.setattr("sys.argv", args + ["/me"])
            assert main() == 2
            report = json.loads((tmp_path / "reports/report.json").read_text())
            assert report["coverage"] == {"inconclusive": 1}
        finally:
            server.shutdown()
            thread.join(timeout=5)
