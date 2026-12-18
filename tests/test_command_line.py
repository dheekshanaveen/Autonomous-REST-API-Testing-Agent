"""Check the initial command-line interface."""

import pytest

from api_tester import __version__
from api_tester.command_line import main


def test_version(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["api-tester", "--version"])
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_help_without_arguments(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["api-tester"])
    assert main() == 0
    assert "Local REST API testing" in capsys.readouterr().out


def test_failed_scan_writes_setup_report(monkeypatch, tmp_path):
    output = tmp_path / "report"
    monkeypatch.setattr("sys.argv", ["api-tester", "scan", "--config", str(tmp_path / "missing.yaml"),
                                     "--output", str(output)])
    assert main() == 2
    assert (output / "report.html").exists()
    assert "FileNotFoundError" in (output / "report.json").read_text(encoding="utf-8")
