"""A loopback-only dashboard for the same scan engine used by the CLI."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.parse import urlsplit
from uuid import uuid4
import json
import secrets
import webbrowser

from api_tester.data_types import TestPlan
from api_tester.plan_tests import build_plan
from api_tester.read_api import inspect_api
from api_tester.scan_api import run_plan
from api_tester.settings import load_settings
from api_tester.write_reports import write_setup_report


class Dashboard:
    def __init__(self, output: Path):
        self.output = output
        self.token = secrets.token_urlsafe(32)
        self.lock = Lock()
        self.cancel = Event()
        self.state = {"status": "idle", "done": 0, "total": 0}
        self.report: Path | None = None
        self.plan: Path | None = None

    def start(self, config: str, replay: bool, minimize: bool, ai: bool) -> None:
        with self.lock:
            if self.state["status"] == "running":
                raise ValueError("A scan is already running.")
            if replay and not self.plan:
                raise ValueError("Run a scan before replaying.")
            previous_plan = self.plan
            self.cancel = Event()
            self.state = {"status": "running", "done": 0, "total": 0}
            self.report = None
        Thread(target=self._work, args=(config, previous_plan if replay else None, minimize, ai),
               daemon=True).start()

    def _work(self, config: str, saved: Path | None, minimize: bool, ai: bool) -> None:
        output = self.output / uuid4().hex
        try:
            settings = load_settings(config)
            if saved:
                data = json.loads(saved.read_text(encoding="utf-8"))
                if data.get("replay_ready") is False:
                    raise ValueError("Review the redacted plan in the CLI before replay.")
                plan = TestPlan.from_dict(data)
            else:
                description = inspect_api(settings.spec, settings.base_url)
                plan = build_plan(description, settings)
                if ai:
                    from api_tester.ai_assistant import ChatProvider, add_suggestions
                    add_suggestions(plan, description, ChatProvider())
            def progress(done: int, total: int) -> None:
                with self.lock:
                    self.state.update(done=done, total=total)
            code, report = run_plan(settings, plan, output, minimize, self.cancel, progress)
            with self.lock:
                self.report = report
                self.plan = output / "test_plan.json"
                self.state.update(status="cancelled" if self.cancel.is_set() else "finished", exit_code=code)
        except Exception as exc:
            try:
                report = write_setup_report(output, exc)
            except OSError:
                report = None
            with self.lock:
                self.report = report
                self.state.update(status="error", message=f"Setup failed ({type(exc).__name__}). Check the settings and API description.")

    def snapshot(self) -> dict:
        with self.lock:
            return {**self.state, "has_report": self.report is not None, "has_plan": self.plan is not None}


def make_server(port: int = 8765, output: Path | None = None) -> ThreadingHTTPServer:
    dashboard = Dashboard(output or Path.cwd() / "reports" / "dashboard")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def allowed(self) -> bool:
            host = self.headers.get("Host", "")
            valid = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            origin = self.headers.get("Origin")
            return host in valid and (not origin or origin in {f"http://{h}" for h in valid})

        def reply(self, status: int, content: str, kind: str = "application/json") -> None:
            raw = content.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if not self.allowed():
                return self.reply(403, "{}")
            path = urlsplit(self.path).path
            if path == "/":
                page = files("api_tester").joinpath("dashboard.html").read_text(encoding="utf-8")
                return self.reply(200, page.replace("__TOKEN__", dashboard.token), "text/html")
            if path == "/status":
                return self.reply(200, json.dumps(dashboard.snapshot()))
            if path == "/report":
                with dashboard.lock:
                    report = dashboard.report
                if report:
                    return self.reply(200, report.read_text(encoding="utf-8"), "text/html")
            self.reply(404, "{}")

        def do_POST(self):
            if not self.allowed() or not secrets.compare_digest(self.headers.get("X-Scan-Token", ""), dashboard.token):
                return self.reply(403, "{}")
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size < 0 or size > 16384:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(size) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError("Expected an object.")
                if self.path == "/cancel":
                    dashboard.cancel.set()
                elif self.path == "/scan":
                    config = data.get("config", "")
                    if not isinstance(config, str) or not config:
                        raise ValueError("Enter a settings file path.")
                    dashboard.start(config, data.get("replay") is True, data.get("minimize") is True,
                                    data.get("ai") is True)
                else:
                    return self.reply(404, "{}")
                self.reply(200, "{}")
            except (ValueError, TypeError) as exc:
                self.reply(400, json.dumps({"error": str(exc)}))

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(port: int, open_browser: bool = False) -> None:
    with make_server(port) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Dashboard: {url}", flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
