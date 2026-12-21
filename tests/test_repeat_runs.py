"""Exercise repeated scans against a live, changing local service."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import yaml

from api_tester.command_line import main


def test_repeated_scans_contact_server_and_write_new_reports(tmp_path, monkeypatch):
    state = {"requests": 0, "failing": False}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            state["requests"] += 1
            self.send_response(500 if state["failing"] else 200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        spec = {
            "openapi": "3.1.0", "info": {"title": "Repeat check", "version": "1"},
            "paths": {"/health": {"get": {"operationId": "health", "responses": {
                "200": {"description": "OK", "content": {"application/json": {
                    "schema": {"type": "object", "properties": {"ok": {"type": "boolean"}}}
                }}}
            }}}}
        }
        (tmp_path / "api.yaml").write_text(yaml.safe_dump(spec), encoding="utf-8")
        settings = {
            "authorized": True, "spec": "api.yaml",
            "base_url": f"http://127.0.0.1:{server.server_port}",
            "allowed_paths": ["/health"], "methods": ["GET"],
            "max_requests": 10, "timeout": 3
        }
        config = tmp_path / "settings.yaml"
        config.write_text(yaml.safe_dump(settings), encoding="utf-8")
        reports = []
        for i in range(8):
            # Change the server after the sixth scan. A cached report would stay green.
            state["failing"] = i >= 6
            output = tmp_path / str(i)
            monkeypatch.setattr("sys.argv", ["api-tester", "scan", "--config", str(config),
                                             "--output", str(output)])
            before = state["requests"]
            code = main()
            assert state["requests"] > before
            assert (output / "report.html").is_file()
            data = json.loads((output / "report.json").read_text(encoding="utf-8"))
            reports.append(data["cases"][0]["assessment"]["outcome"])
            assert code == (1 if state["failing"] else 0)
        assert reports[:6] == ["pass"] * 6
        assert reports[6:] == ["confirmed"] * 2
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
