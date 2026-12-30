#!/usr/bin/env python3
"""
Automated unit, security, and client-server parity tests for INT1405 Lab 01.
Chạy: python -m unittest discover -s tests -v
"""

import json
import subprocess
import unittest
from pathlib import Path

from main import app

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_FILE = ROOT / "data" / "sample_payloads.json"
APP_JS = ROOT / "static" / "app.js"


class Lab01ValidationAndSecurityTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_index_page_and_security_headers(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("N23DCCN150", resp.get_data(as_text=True))
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
        self.assertIn("script-src 'self'", resp.headers.get("Content-Security-Policy", ""))
        self.assertEqual(resp.headers.get("Referrer-Policy"), "no-referrer")

    def test_static_js_cache_policy_and_api_no_store(self):
        js_resp = self.client.get("/static/app.js")
        self.assertEqual(js_resp.status_code, 200)
        self.assertIn("max-age=", js_resp.headers.get("Cache-Control", ""))
        js_resp.close()

        rules_resp = self.client.get("/api/rules")
        self.assertEqual(rules_resp.status_code, 200)
        self.assertEqual(rules_resp.headers.get("Cache-Control"), "no-store")
        policy = rules_resp.get_json()
        self.assertIn("username", policy["fields"])
        # Ensure reserved usernames are NOT leaked in public /api/rules contract
        self.assertNotIn("admin", json.dumps(policy).lower())

    def test_health_endpoint(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "ok")

    def test_all_sample_payloads(self):
        samples = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["cases"]
        for case in samples:
            with self.subTest(case=case["id"]):
                resp = self.client.post("/api/register", json=case["payload"])
                body = resp.get_json()
                self.assertEqual(resp.status_code, case["expected_http_status"])
                self.assertEqual(body["validation_stage"], case["expected_stage"])
                self.assertGreaterEqual(body["server_cpu_ms"], 0.0)
                # Ensure password is never echoed back in any response
                pwd = case["payload"].get("password")
                if isinstance(pwd, str) and pwd.strip():
                    self.assertNotIn(pwd, resp.get_data(as_text=True))

    def test_non_json_content_type_returns_415(self):
        resp = self.client.post(
            "/api/register",
            data="username=ab",
            content_type="application/x-www-form-urlencoded",
        )
        self.assertEqual(resp.status_code, 415)
        self.assertEqual(resp.get_json()["validation_stage"], "server_transport")

    def test_non_object_json_returns_400(self):
        for raw_json in ["[]", '"hello"', "123", "null"]:
            with self.subTest(raw_json=raw_json):
                resp = self.client.post(
                    "/api/register",
                    data=raw_json,
                    content_type="application/json",
                )
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.get_json()["validation_stage"], "server_transport")

    def test_oversized_payload_returns_413(self):
        big = json.dumps({"username": "abc", "padding": "x" * (17 * 1024)})
        resp = self.client.post("/api/register", data=big, content_type="application/json")
        self.assertEqual(resp.status_code, 413)
        self.assertEqual(resp.get_json()["validation_stage"], "server_transport")

    def test_wan_header_validation_and_bounds(self):
        for bad_val in ["-5", "1001", "abc", "NaN", "Infinity"]:
            with self.subTest(wan_header=bad_val):
                resp = self.client.post(
                    "/api/register",
                    json={"username": "ab"},
                    headers={"X-Simulated-WAN-Ms": bad_val},
                )
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.get_json()["validation_stage"], "server_transport")

    def test_bypass_header_never_skips_server_validation(self):
        resp = self.client.post(
            "/api/register",
            json={"username": "ab", "email": "bad", "age": "5", "password": "123"},
            headers={"X-Client-Bypass": "1"},
        )
        self.assertEqual(resp.status_code, 400)
        body = resp.get_json()
        self.assertEqual(body["validation_stage"], "server_format")
        self.assertEqual(len(body["errors"]), 4)

    def test_email_boundary_edge_cases(self):
        bad_emails = [
            "a..b@student.ptithcm.edu.vn",
            ".abc@student.ptithcm.edu.vn",
            "abc.@student.ptithcm.edu.vn",
            ("a" * 65) + "@ptithcm.edu.vn",
            ("a" * 60) + "@" + ("b" * 192) + ".com",
        ]
        for email in bad_emails:
            with self.subTest(email_len=len(email), email=email[:20]):
                resp = self.client.post(
                    "/api/register",
                    json={
                        "username": "sinh_vien_01",
                        "email": email,
                        "age": "21",
                        "password": "MatKhauManh123",
                    },
                )
                self.assertEqual(resp.status_code, 400)
                self.assertIn("email", resp.get_json()["field_errors"])

    def test_age_int_vs_bool_and_bounds(self):
        ok_resp = self.client.post(
            "/api/register",
            json={
                "username": "sinh_vien_01",
                "email": "n23dccn150@student.ptithcm.edu.vn",
                "age": 21,
                "password": "MatKhauManh123",
            },
        )
        self.assertEqual(ok_resp.status_code, 200)

        for bad_age in [12, 121, True, False, 21.5, "21.0", "٢١"]:
            with self.subTest(bad_age=bad_age):
                resp = self.client.post(
                    "/api/register",
                    json={
                        "username": "sinh_vien_01",
                        "email": "n23dccn150@student.ptithcm.edu.vn",
                        "age": bad_age,
                        "password": "MatKhauManh123",
                    },
                )
                self.assertEqual(resp.status_code, 400)
                self.assertIn("age", resp.get_json()["field_errors"])

    def test_password_max_len_and_nul_byte(self):
        for bad_pwd in ["a" * 129, "valid\x00pwd", "        ", "short"]:
            with self.subTest(pwd_len=len(bad_pwd)):
                resp = self.client.post(
                    "/api/register",
                    json={
                        "username": "sinh_vien_01",
                        "email": "n23dccn150@student.ptithcm.edu.vn",
                        "age": "21",
                        "password": bad_pwd,
                    },
                )
                self.assertEqual(resp.status_code, 400)
                self.assertIn("password", resp.get_json()["field_errors"])

    def test_js_and_python_format_parity_via_node(self):
        """Executes validateClient from static/app.js in Node and asserts parity with Python."""
        cases = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["cases"]
        # Extract pure validation functions from static/app.js up to clearTask2FieldErrors
        js_src = APP_JS.read_text(encoding="utf-8")
        marker = "function clearTask2FieldErrors()"
        self.assertIn(marker, js_src)
        snippet = js_src.split(marker, 1)[0]
        # Replace DOM-only / top-level browser globals cleanly for Node sandbox
        node_driver = (
            "const { TextEncoder } = require('util');\n"
            + snippet
            + "\nconst payload = JSON.parse(process.argv[1]);\n"
            + "console.log(JSON.stringify(validateClient(payload)));\n"
        )
        for case in cases:
            if case["id"] == "taken_username_authoritative":
                # Client must pass format check; Server alone rejects uniqueness
                expected_client_ok = True
            else:
                expected_client_ok = case["expected_http_status"] == 200
            proc = subprocess.run(
                ["node", "-e", node_driver, json.dumps(case["payload"])],
                capture_output=True,
                text=True,
                check=True,
            )
            client_res = json.loads(proc.stdout)
            with self.subTest(case=case["id"]):
                self.assertEqual(len(client_res["errors"]) == 0, expected_client_ok)


if __name__ == "__main__":
    unittest.main()
