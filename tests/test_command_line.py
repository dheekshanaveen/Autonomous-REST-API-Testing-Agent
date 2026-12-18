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
