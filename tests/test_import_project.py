"""Project imports must be bounded, non-executing and usable for detection."""

import io
import json
from pathlib import Path
import stat
import zipfile

import httpx
import pytest

from api_tester.command_line import main
from api_tester.detect_project import detect_project
from api_tester.import_project import github_archive_url, prepare_project


def make_zip(path, entries):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return path


APP = """from fastapi import FastAPI
app = FastAPI()
@app.get('/health')
def health(): pass
raise RuntimeError('must never run')
"""


def test_import_zip_detect_and_isolate(tmp_path, monkeypatch, capsys):
    archive = make_zip(tmp_path / "project.zip", [
        ("project-main/main.py", APP),
        ("project-main/.env", "SECRET=do-not-import"),
        ("project-main/node_modules/example/file.js", "dependency"),
    ])
    storage = tmp_path / "copies"
    monkeypatch.setattr("sys.argv", ["api-tester", "detect", str(archive), "--projects-dir", str(storage)])
    assert main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["source_kind"] == "zip"
    assert result["import_skipped"] == 2
    assert result["local_get_paths"] == ["/health"]
    root = Path(result["project_root"])
    assert root.is_relative_to(storage)
    assert not (root / ".env").exists()
    assert (root / "main.py").read_text() == APP
    assert archive.exists()
    second = prepare_project(str(archive), storage)
    assert second["root"] != str(root)
    assert detect_project(second["root"])["local_get_paths"] == ["/health"]


@pytest.mark.parametrize("name", ["../escape.py", "/absolute.py", "dir/../../escape.py",
                                    "dir\\escape.py", "C:/escape.py", "CON.txt", "dir/./file.py"])
def test_reject_unsafe_zip_paths_and_remove_partial_copy(tmp_path, name):
    # ZipInfo normalizes backslashes when archives are created on Windows.
    stored = name.replace("\\", "/")
    archive = make_zip(tmp_path / "bad.zip", [(stored, "bad")])
    if stored != name:
        archive.write_bytes(archive.read_bytes().replace(stored.encode(), name.encode()))
    storage = tmp_path / "copies"
    with pytest.raises(ValueError, match="unsafe"):
        prepare_project(str(archive), storage)
    assert not list(storage.iterdir())
    assert not (tmp_path / "escape.py").exists()


def test_reject_zip_symlink_and_case_collisions(tmp_path):
    link = zipfile.ZipInfo("src/link.py")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    archive = make_zip(tmp_path / "link.zip", [(link, "../../outside")])
    with pytest.raises(ValueError, match="link"):
        prepare_project(str(archive), tmp_path / "copies")
    archive = make_zip(tmp_path / "duplicate.zip", [("Src/a.py", "x"), ("src/A.py", "y")])
    with pytest.raises(ValueError, match="duplicate"):
        prepare_project(str(archive), tmp_path / "copies")


def test_zip_limits_empty_damaged_and_folder(tmp_path, monkeypatch):
    import api_tester.import_project as importer
    storage = tmp_path / "copies"
    assert prepare_project(str(tmp_path), storage)["kind"] == "folder"
    damaged = tmp_path / "bad.zip"
    damaged.write_bytes(b"not a zip")
    with pytest.raises(ValueError, match="invalid"):
        prepare_project(str(damaged), storage)
    empty = make_zip(tmp_path / "empty.zip", [])
    with pytest.raises(ValueError, match="no project files"):
        prepare_project(str(empty), storage)
    monkeypatch.setattr(importer, "MAX_ENTRY", 5)
    oversized = make_zip(tmp_path / "large.zip", [("app.py", "123456")])
    with pytest.raises(ValueError, match="per-file"):
        prepare_project(str(oversized), storage)
    assert not list(storage.iterdir())


def test_large_skipped_dependency_does_not_block_source(tmp_path, monkeypatch):
    import api_tester.import_project as importer
    monkeypatch.setattr(importer, "MAX_ENTRY", 15)
    archive = make_zip(tmp_path / "project.zip", [("app.py", "pass"), (".venv/large.bin", "a" * 100)])
    prepared = prepare_project(str(archive), tmp_path / "copies")
    assert prepared["skipped"] == 1
    assert (Path(prepared["root"]) / "app.py").read_text() == "pass"


def test_github_download_only_trusted_redirects(tmp_path):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("owner-project-abc/main.py", APP)
    seen = []
    def handle(request):
        seen.append(str(request.url))
        if request.url.host == "api.github.com":
            return httpx.Response(302, headers={"Location": "https://codeload.github.com/owner/project/zip/abc"})
        return httpx.Response(200, content=data.getvalue())
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = prepare_project("https://github.com/owner/project.git", tmp_path / "copies", client=client)
    assert result["kind"] == "github"
    assert detect_project(result["root"])["local_get_paths"] == ["/health"]
    assert len(seen) == 2
    assert not list((tmp_path / "copies").rglob("download.zip"))

    def bad_redirect(_request):
        return httpx.Response(302, headers={"Location": "https://example.com/steal"})
    with httpx.Client(transport=httpx.MockTransport(bad_redirect)) as client:
        with pytest.raises(ValueError, match="unexpected address"):
            prepare_project("https://github.com/owner/project", tmp_path / "copies", client=client)


@pytest.mark.parametrize("url", ["http://github.com/a/b", "https://evil.com/a/b", "https://github.com/a/b/tree/main",
                                  "https://a:secret@github.com/a/b", "https://github.com/a/b?token=secret"])
def test_reject_non_repository_urls(url):
    with pytest.raises(ValueError):
        github_archive_url(url)
