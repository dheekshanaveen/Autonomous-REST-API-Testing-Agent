"""Prepare a folder, ZIP or public GitHub repository for offline inspection.

Imports are disposable copies; no application files are executed or installed.
"""

from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit
import re
import shutil
import stat
import tempfile
import zipfile

import httpx


MAX_DOWNLOAD = 80 * 1024 * 1024
MAX_UNPACKED = 200 * 1024 * 1024
MAX_ENTRY = 25 * 1024 * 1024
MAX_ENTRIES = 10_000
MAX_DEPTH = 25
CHUNK = 64 * 1024
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__macosx", "__pycache__"}
RESERVED = re.compile(r"(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?$")
REPOSITORY = re.compile(r"^/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9_.-]{1,100})$")


def github_archive_url(source: str) -> str:
    """Accept a GitHub repository root, not arbitrary URLs or URL credentials."""
    url = urlsplit(source.strip())
    if (url.scheme.lower() != "https" or (url.hostname or "").lower() != "github.com"
            or url.username or url.password or url.port not in (None, 443) or url.query or url.fragment):
        raise ValueError("Use a GitHub repository link such as https://github.com/owner/repository.")
    path = url.path.rstrip("/")
    if path.lower().endswith(".git"):
        path = path[:-4]
    match = REPOSITORY.fullmatch(path)
    if not match or match.group(2) in {".", ".."}:
        raise ValueError("Use a GitHub repository root, not a file or branch link.")
    return f"https://api.github.com/repos/{match.group(1)}/{match.group(2)}/zipball"


def _download_github(source: str, target: Path, client: httpx.Client | None = None) -> None:
    """Download a bounded public archive, following only GitHub-owned HTTPS redirects."""
    url = github_archive_url(source)
    own_client = client is None
    session = client or httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0), follow_redirects=False)
    try:
        for _ in range(4):
            with session.stream("GET", url, headers={"Accept": "application/vnd.github+json",
                                                       "User-Agent": "TTPlus-project-inspector"}) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError("GitHub returned a redirect without a destination.")
                    url = urljoin(url, location)
                    parsed = urlsplit(url)
                    if (parsed.scheme != "https" or parsed.hostname not in {"api.github.com", "codeload.github.com"}
                            or parsed.username or parsed.password or parsed.port not in (None, 443)):
                        raise ValueError("GitHub redirected the download to an unexpected address.")
                    continue
                response.raise_for_status()
                length = response.headers.get("content-length")
                if length and (not length.isdigit() or int(length) > MAX_DOWNLOAD):
                    raise ValueError("The GitHub archive exceeds the download limit.")
                total = 0
                with target.open("wb") as output:
                    for chunk in response.iter_bytes(CHUNK):
                        total += len(chunk)
                        if total > MAX_DOWNLOAD:
                            raise ValueError("The GitHub archive exceeds the download limit.")
                        output.write(chunk)
                return
        raise ValueError("Too many GitHub redirects.")
    finally:
        if own_client:
            session.close()


def _archive_path(info: zipfile.ZipInfo) -> tuple[str, ...]:
    # On Windows ZipInfo normalizes backslashes in filename; preserve the raw name for validation.
    name = info.orig_filename
    if not name or "\\" in name or "\x00" in name or name.startswith("/"):
        raise ValueError("The ZIP contains an unsafe file path.")
    parts = PurePosixPath(name).parts
    if (not parts or len(parts) > MAX_DEPTH or any(
            p in {".", ".."} or any(c in p for c in ':<>"|?*') or p.endswith((" ", ".")) or RESERVED.fullmatch(p)
            or any(ord(c) < 32 for c in p) for p in parts)):
        raise ValueError("The ZIP contains an unsafe file path.")
    # PurePosixPath normalizes '.', so inspect raw segments too.
    if any(p in {".", "..", ""} for p in name.rstrip("/").split("/")):
        raise ValueError("The ZIP contains an unsafe file path.")
    mode = info.external_attr >> 16
    kind = stat.S_IFMT(mode)
    if kind not in {0, stat.S_IFREG, stat.S_IFDIR}:
        raise ValueError("The ZIP contains a link or unsupported special file.")
    if info.flag_bits & 1:
        raise ValueError("Password-protected ZIP files are not supported.")
    return parts


def extract_archive(archive: Path, destination: Path) -> tuple[Path, int]:
    """Extract validated entries without trusting archive paths, permissions or sizes."""
    skipped = 0
    try:
        with zipfile.ZipFile(archive) as zf:
            entries = zf.infolist()
            if len(entries) > MAX_ENTRIES:
                raise ValueError("The ZIP contains too many entries.")
            total = 0
            seen: set[str] = set()
            accepted = []
            for info in entries:
                parts = _archive_path(info)
                key = "/".join(parts).casefold()
                if key in seen:
                    raise ValueError("The ZIP contains duplicate paths.")
                seen.add(key)
                # Skipped dependencies and environment files are never expanded; large virtual
                # environments in a project archive should not prevent inspecting its source.
                if any(p.casefold() in SKIP_DIRS for p in parts) or parts[-1].lower().startswith(".env"):
                    skipped += 1
                    continue
                if info.file_size > MAX_ENTRY:
                    raise ValueError("A file in the ZIP exceeds the per-file limit.")
                total += info.file_size
                if total > MAX_UNPACKED:
                    raise ValueError("The uncompressed ZIP exceeds the size limit.")
                if info.file_size > 1024 * 1024 and info.file_size > max(info.compress_size, 1) * 1000:
                    raise ValueError("The ZIP contains an unusually compressed file.")
                accepted.append((info, parts))
            written = 0
            for info, parts in accepted:
                path = destination.joinpath(*parts)
                if info.is_dir():
                    path.mkdir(parents=True, exist_ok=True)
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as inp, path.open("xb") as out:
                    count = 0
                    while chunk := inp.read(CHUNK):
                        count += len(chunk)
                        written += len(chunk)
                        if count > info.file_size or count > MAX_ENTRY or written > MAX_UNPACKED:
                            raise ValueError("The ZIP expanded beyond its declared size.")
                        out.write(chunk)
            roots = list(destination.iterdir())
            if not roots:
                raise ValueError("The ZIP has no project files to inspect.")
            root = roots[0] if len(roots) == 1 and roots[0].is_dir() else destination
            return root, skipped
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, NotImplementedError) as exc:
        raise ValueError("The ZIP is invalid, damaged or uses unsupported compression.") from exc


def prepare_project(source: str, storage: Path, *, client: httpx.Client | None = None) -> dict:
    """Return a local project folder, copying archives into a fresh storage directory."""
    source = source.strip()
    if not source:
        raise ValueError("Choose a project folder, ZIP file or GitHub repository link.")
    remote = source.lower().startswith(("https://", "http://"))
    if not remote:
        path = Path(source).expanduser().resolve(strict=True)
        if path.is_dir():
            return {"root": str(path), "kind": "folder", "skipped": 0}
        if not path.is_file() or path.suffix.lower() != ".zip":
            raise ValueError("Choose a project folder or a .zip file.")
        if path.stat().st_size > MAX_DOWNLOAD:
            raise ValueError("The ZIP exceeds the archive size limit.")
    else:
        github_archive_url(source)  # Reject invalid URLs before creating anything.
    storage = Path(storage).expanduser().resolve()
    storage.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="project-", dir=storage))
    try:
        if remote:
            archive = work / "download.zip"
            _download_github(source, archive, client)
        else:
            archive = path
        destination = work / "files"
        destination.mkdir()
        project, skipped = extract_archive(archive, destination)
        if remote:
            archive.unlink()
        return {"root": str(project), "kind": "github" if remote else "zip", "skipped": skipped}
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
