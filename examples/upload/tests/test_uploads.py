"""Check all four programs against a loopback server with synthetic credentials."""
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXAMPLES = Path(__file__).resolve().parents[2]
WORKSPACE = "00000000-0000-4000-8000-000000000001"
SOURCE = "00000000-0000-4000-8000-000000000002"
OWNER = "00000000-0000-4000-8000-000000000003"
KEY = "synthetic-upload-key"
TENANT = "demo"
ROUTE = f"/workspace/v1/workspaces/{WORKSPACE}/data-sources/{SOURCE}/documents:bulk"


class UploadHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.requests.append((self.path, self.headers, json.loads(body)))
        status, response = self.server.reply
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if status == 307:
            self.send_header("Location", "/unexpected")
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())


def programs():
    java = EXAMPLES / "java"
    dependencies = (java / "target/example-classpath.txt").read_text().strip()
    classpath = os.pathsep.join(["target/classes", dependencies])
    yield java, ["java", "-cp", classpath, "examples.upload.UploadDocuments"]
    yield EXAMPLES / "upload/python", [sys.executable, "upload.py"]
    yield EXAMPLES / "typescript", ["node", "dist/src/upload/upload.js"]
    yield EXAMPLES / "upload/rest", ["bash", "upload.sh"]


def expected_batch():
    sample = json.loads((EXAMPLES / "upload/documents.json").read_text())
    for document in sample["documents"]:
        document["owners"] = [OWNER]
        document["tenant_id"] = TENANT
        for relationship in document.get("relationships", []):
            relationship["target"]["source_id"] = SOURCE
    return sample


class DocumentExamples(unittest.TestCase):
    def test_source_contract_and_document_access_examples(self):
        batch = json.loads((EXAMPLES / "upload/documents.json").read_text())
        guide = (EXAMPLES.parent / "docs/WORKPLACE_INGESTION.md").read_text()
        fragments = [json.loads(block) for block in re.findall(r"```json\n(.*?)```", guide, re.S)]
        required = {
            "document_id", "source_type", "title", "content", "source_url", "updated_at",
            "tenant_id", "owners", "groups", "roles", "security_keys",
        }
        access_fields = {"owners", "groups", "roles", "security_keys"}
        policy, handbook = batch["documents"]
        for document in (policy, handbook):
            self.assertTrue(required.issubset(document))
            self.assertNotIn("workspace_id", document)
            self.assertNotIn("source_id", document)
            self.assertIn({field: document[field] for field in access_fields}, fragments)
        target = policy["relationships"][0]["target"]
        self.assertEqual(target["native_id"], handbook["source_native_id"])
        self.assertEqual(policy["security_keys"], [])
        self.assertTrue(handbook["security_keys"])


class UploadExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), UploadHandler)
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.worker.join()
        cls.server.server_close()

    def check_programs(self, status, receipt, success, *, crawler_managed=False):
        env = {
            "PATH": os.environ["PATH"],
            "HOME": os.environ["HOME"],
            "SMARTSEARCH_API_BASE_URL": f"http://127.0.0.1:{self.server.server_port}",
            "SMARTSEARCH_WORKSPACE_ID": WORKSPACE,
            "SMARTSEARCH_SOURCE_ID": SOURCE,
            "SMARTSEARCH_DOCUMENT_OWNER": OWNER,
            "SMARTSEARCH_TENANT_ID": TENANT,
            "SMARTSEARCH_INGESTION_KEY": KEY,
        }
        for directory, command in programs():
            with self.subTest(program=directory.name, status=status):
                self.server.requests = []
                self.server.reply = status, receipt
                result = subprocess.run(
                    command, cwd=directory, env=env, timeout=20, text=True, capture_output=True
                )
                output = result.stdout + result.stderr
                self.assertEqual("separate upload source and key" in output, crawler_managed, output)
                self.assertNotIn(KEY, output)
                self.assertNotIn("Refunds are available", output)
                self.assertEqual(result.returncode == 0, success, output)
                self.assertEqual(len(self.server.requests), 1, output)
                route, headers, body = self.server.requests[0]
                self.assertEqual(route, ROUTE)
                self.assertEqual(headers.get_all("Authorization"), ["ApiKey " + KEY])
                self.assertEqual(headers.get_content_type(), "application/json")
                self.assertEqual(body, expected_batch())
                if success:
                    self.assertIn("Accepted 2 documents", output)

    def test_accepted_before_indexing(self):
        self.check_programs(200, {"accepted_count": 2, "indexed": 0}, True)

    def test_incomplete_receipt(self):
        self.check_programs(200, {"accepted_count": 1}, False)

    def test_denied(self):
        self.check_programs(403, {"error": {"message": KEY}}, False)

    def test_crawler_ownership_guidance(self):
        for code in ("CRAWLER_MANAGED_SOURCE", "CRAWLER_OUTPUT_OWNED"):
            with self.subTest(code=code):
                receipt = {"error": {"code": code, "message": KEY}}
                self.check_programs(403, receipt, False, crawler_managed=True)

    def test_ownership_guidance_requires_forbidden_status(self):
        receipt = {"error": {"code": "CRAWLER_MANAGED_SOURCE", "message": KEY}}
        self.check_programs(500, receipt, False)

    def test_does_not_follow_redirect(self):
        self.check_programs(307, {}, False)
