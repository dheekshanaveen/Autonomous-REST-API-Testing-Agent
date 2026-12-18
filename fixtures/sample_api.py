"""Local test API with optional, deliberately introduced faults."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit
import argparse
import json
import uuid


def make_server(port: int = 8766, faults: bool = False) -> ThreadingHTTPServer:
    items: dict[str, dict] = {}
    lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def reply(self, status, data):
            content = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def user(self):
            return {"Bearer owner-demo": "owner", "Bearer other-demo": "other"}.get(
                self.headers.get("Authorization", ""))

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/catalog":
                return self.reply(200, {"price": "12" if faults else 12})
            user = self.user()
            if not user:
                return self.reply(401, {"error": "Sign in required"})
            if path == "/me":
                return self.reply(200, {"id": user})
            if path.startswith("/items/"):
                with lock:
                    item = items.get(path.split("/")[-1])
                if not item:
                    return self.reply(404, {"error": "Not found"})
                if not faults and item["owner"] != user:
                    return self.reply(403, {"error": "Forbidden"})
                return self.reply(200, item)
            return self.reply(404, {"error": "Not found"})

        def do_POST(self):
            path = urlsplit(self.path).path
            if path == "/reset":
                with lock:
                    items.clear()
                return self.reply(200, {"reset": True})
            user = self.user()
            if not user:
                return self.reply(401, {"error": "Sign in required"})
            if path != "/items":
                return self.reply(404, {"error": "Not found"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    raise ValueError()
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict) or not isinstance(body.get("name"), str) or not body["name"]:
                    raise ValueError()
            except (ValueError, TypeError):
                return self.reply(422, {"error": "A name is required"})
            item = {"id": uuid.uuid4().hex, "owner": user, "name": body["name"]}
            with lock:
                items[item["id"]] = item
            return self.reply(201, item)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--faults", action="store_true")
    args = parser.parse_args()
    with make_server(args.port, args.faults) as server:
        print(f"Sample API listening on http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
