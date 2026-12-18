"""Exercise dashboard actions through loopback HTTP."""
from pathlib import Path
from threading import Thread
from time import monotonic, sleep
import re

import httpx
import yaml

from api_tester.local_dashboard import make_server
from fixtures.sample_api import make_server as make_sample

ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_scan_and_replay(tmp_path):
    with make_sample(0, False) as api, make_server(0, tmp_path / "reports") as dashboard:
        workers = [Thread(target=s.serve_forever, daemon=True) for s in (api, dashboard)]
        for worker in workers:
            worker.start()
        try:
            settings = yaml.safe_load((ROOT / "fixtures/scan_settings.yaml").read_text())
            settings["base_url"] = f"http://127.0.0.1:{api.server_port}"
            settings["spec"] = str(ROOT / "fixtures/sample_api.yaml")
            config = tmp_path / "settings.yaml"
            config.write_text(yaml.safe_dump(settings), encoding="utf-8")
            with httpx.Client(base_url=f"http://127.0.0.1:{dashboard.server_port}", trust_env=False) as client:
                token = re.search(r'const token = "([^"]+)"', client.get("/").text)[1]
                assert client.post("/scan", json={"config": str(config)}).status_code == 403
                assert client.get("/", headers={"Host": "evil.example"}).status_code == 403
                headers = {"X-Scan-Token": token}
                for replay in (False, True):
                    assert client.post("/scan", headers=headers,
                                       json={"config": str(config), "replay": replay}).status_code == 200
                    deadline = monotonic() + 30
                    while monotonic() < deadline:
                        status = client.get("/status").json()
                        if status["status"] != "running":
                            break
                        sleep(.05)
                    assert status["status"] == "finished", status
                    assert status["exit_code"] == 0
                    assert client.get("/report").status_code == 200
        finally:
            for server in (dashboard, api):
                server.shutdown()
            for worker in workers:
                worker.join(timeout=5)
