"""Run complete programs against loopback HTTP with synthetic credentials only.

First compile Java and generate target/quickstart-classpath.txt (see the guide).
Run this suite with Python's published smartsearch-ai==4.7.0 installed.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = "00000000-0000-4000-8000-000000000001"
AGENT = "00000000-0000-4000-8000-000000000002"
SECRET = "synthetic-secret& +$never-real"
TOKEN = "synthetic-access-token-never-real"


class Handler(BaseHTTPRequestHandler):
    scenario = "success"
    requests = []

    def log_message(self, *_):
        pass

    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.path.endswith("/protocol/openid-connect/token"):
            self.requests.append(("auth", parse_qs(data.decode()), {}))
            body = {"access_token": TOKEN, "expires_in": 300, "token_type": "Bearer"}
        else:
            request = json.loads(data)
            operation = self.path.rsplit("/", 1)[-1]
            self.requests.append((operation, request, dict(self.headers)))
            mode = "retrieval_only" if operation == "search" else "answer"
            body = {"status": "COMPLETED", "mode": mode,
                    "sources": [{"source_id": "fixture-source", "document_id": "fixture-document"}]}
            if mode == "answer":
                body["answer"] = "Fixture answer"
            if operation == "chat":
                body["session_id"] = "fixture-session"
                if self.scenario == "missing_session":
                    body.pop("session_id")
                elif self.scenario == "changed_session" and request.get("session_id"):
                    body["session_id"] = "another-session"
            if self.scenario == "unfinished":
                body.update(status="FAILED", error={"message": SECRET})
        encoded = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


class CompleteQuickstartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cp = ROOT / "java/target/quickstart-classpath.txt"
        if not cp.is_file():
            raise RuntimeError("Build Java and generate target/quickstart-classpath.txt first")
        cls.commands = {
            "java": ["java", "-cp", str(ROOT / "java/target/classes") + os.pathsep + cp.read_text().strip(), "SmartSearchExample"],
            "python": [sys.executable, str(ROOT / "python/example.py")],
            "rest": ["bash", str(ROOT / "rest/example.sh")],
        }

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def run_program(self, language, scenario):
        Handler.scenario, Handler.requests = scenario, []
        environment = {k: v for k, v in os.environ.items() if not k.startswith("SMARTSEARCH_")}
        environment.update({"SMARTSEARCH_API_BASE_URL": self.base,
                            "SMARTSEARCH_ADMIN_BASE_URL": self.base,
                            "SMARTSEARCH_AUTH_BASE_URL": self.base,
                            "SMARTSEARCH_REALM": "fixture",
                            "SMARTSEARCH_CLIENT_ID": "fixture-client",
                            "SMARTSEARCH_CLIENT_SECRET": SECRET,
                            "SMARTSEARCH_WORKSPACE_ID": WORKSPACE,
                            "SMARTSEARCH_AGENT_ID": AGENT})
        result = subprocess.run(self.commands[language], env=environment, capture_output=True, text=True, timeout=30)
        self.assertNotIn(SECRET, result.stdout + result.stderr)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)
        return result

    def test_complete_flow_uses_real_sdk_wire_contract_and_session(self):
        for language in self.commands:
            with self.subTest(language=language):
                result = self.run_program(language, "success")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([r[0] for r in Handler.requests], ["auth", "search", "query", "chat", "chat"])
                auth = Handler.requests[0][1]
                self.assertEqual(auth["grant_type"], ["client_credentials"])
                self.assertEqual(auth["client_secret"], [SECRET])
                for operation, request, headers in Handler.requests[1:]:
                    self.assertEqual(headers["Authorization"], "Bearer " + TOKEN)
                    self.assertEqual(request["agent_id"], AGENT)
                    self.assertEqual(request["memory_mode"], "standard")
                    self.assertEqual(request["options"]["output"], "full")
                    self.assertTrue(request["options"]["include_sources"])
                    if operation == "query":
                        self.assertEqual(request["mode"], "answer")
                self.assertNotIn("session_id", Handler.requests[3][1])
                self.assertEqual(Handler.requests[4][1]["session_id"], "fixture-session")
                self.assertIn("Fixture answer", result.stdout)
                self.assertIn("fixture-source", result.stdout)

    def test_http_200_without_completed_run_fails(self):
        for language in self.commands:
            with self.subTest(language=language):
                result = self.run_program(language, "unfinished")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual([r[0] for r in Handler.requests], ["auth", "search"])

    def test_missing_initial_session_stops_before_followup(self):
        for language in self.commands:
            with self.subTest(language=language):
                result = self.run_program(language, "missing_session")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual([r[0] for r in Handler.requests], ["auth", "search", "query", "chat"])

    def test_changed_followup_session_fails(self):
        for language in self.commands:
            with self.subTest(language=language):
                result = self.run_program(language, "changed_session")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len(Handler.requests), 5)


if __name__ == "__main__":
    unittest.main()
