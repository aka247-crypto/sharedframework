import sys
import tempfile
import unittest
import json
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sharedframework.fastapi_logging import create_browser_log_router
from sharedframework.logging_system import LoggingManager
from examples.logging_example import create_app


class BrowserRouteTests(unittest.TestCase):
    def test_auth_validation_and_log_delivery(self):
        with tempfile.TemporaryDirectory() as root:
            manager = LoggingManager(
                workspace_root=Path(root),
                event_bus=None,
                config={"sinks": {"console": {"enabled": False}, "file": {"enabled": True}}},
            )

            def authorize(x_token: str = Header(default="")):
                if x_token != "allowed":
                    raise HTTPException(status_code=401)

            app = FastAPI()
            app.include_router(create_browser_log_router(manager, dependencies=[authorize]))
            with TestClient(app) as client:
                payload = {"kind": "console", "level": "ERROR", "message": "browser message"}
                self.assertEqual(client.post("/api/client-logs", json=payload).status_code, 401)
                self.assertEqual(client.post("/api/client-logs", json=payload, headers={"x-token": "allowed"}).status_code, 204)
                payload["message"] = "x" * 4001
                self.assertEqual(client.post("/api/client-logs", json=payload, headers={"x-token": "allowed"}).status_code, 422)
            manager.close()
            self.assertEqual([r["message"] for r in manager.get_buffer()], ["browser message"])

    def test_complete_example_logs_backend_and_browser(self):
        with tempfile.TemporaryDirectory() as root:
            app = create_app(workspace_root=Path(root))
            with TestClient(app, client=("127.0.0.1", 50000)) as client:
                self.assertEqual(client.get("/api/demo").json(), {"count": 1})
                self.assertEqual(
                    client.post(
                        "/api/client-logs",
                        json={"kind": "console", "level": "INFO", "message": "browser message"},
                    ).status_code,
                    204,
                )
            path = next((Path(root) / "logs").glob("*.log"))
            records = [json.loads(line) for line in path.read_text().splitlines()]
            names = [record["event_name"] for record in records]
            self.assertIn("state_change", names)
            self.assertIn("event.incremented", names)
            self.assertIn("demo.increment", names)
            self.assertIn("python.example", names)
            self.assertIn("browser.console", names)
