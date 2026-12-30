#!/usr/bin/env python3
"""
INT1405 Hệ thống Phân tán — Lecture 01
Practical Lab: Client-Server Form-Validation Split Layout (Latency Hiding)

Sinh viên: Nguyễn Quốc Dương (N23DCCN150) - n23dccn150@student.ptithcm.edu.vn
Chạy ứng dụng: python main.py -> http://127.0.0.1:5000
"""

import hashlib
import math
import os
import re
import time
from typing import Any

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024  # 16 KB DoS guard

USERNAME_PATTERN_STR = r"^[A-Za-z][A-Za-z0-9_]{2,19}$"
EMAIL_PATTERN_STR = r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$"
AGE_PATTERN_STR = r"^[0-9]{1,3}$"

USERNAME_RE = re.compile(USERNAME_PATTERN_STR)
EMAIL_RE = re.compile(EMAIL_PATTERN_STR)
AGE_RE = re.compile(AGE_PATTERN_STR)
CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")

EMAIL_MAX_LEN = 254
EMAIL_LOCAL_MAX_LEN = 64
AGE_MIN = 13
AGE_MAX = 120
PASSWORD_MIN_LEN = 8
PASSWORD_MAX_LEN = 128
MAX_SIMULATED_WAN_MS = 1000.0

# Demo reserved usernames (production: DB UNIQUE constraint + transaction locking)
TAKEN_USERS = frozenset({"admin", "root", "test", "user"})

# Explicit Policy Contract (Lecture 01 Slide 7: Separate Policy from Mechanism)
VALIDATION_POLICY = {
    "version": "1.0.0",
    "fields": {
        "username": {
            "required": True,
            "type": "string",
            "trim": True,
            "pattern": USERNAME_PATTERN_STR,
            "min_length": 3,
            "max_length": 20,
            "description": "3–20 ký tự ASCII, bắt đầu bằng chữ cái, chỉ gồm chữ cái, số hoặc dấu gạch dưới (_).",
        },
        "email": {
            "required": True,
            "type": "string",
            "trim": True,
            "pattern": EMAIL_PATTERN_STR,
            "max_length": EMAIL_MAX_LEN,
            "local_max_length": EMAIL_LOCAL_MAX_LEN,
            "disallow_consecutive_dots": True,
            "description": "Đúng định dạng email (VD: sv01@student.ptithcm.edu.vn), tối đa 254 ký tự (RFC 5321).",
        },
        "age": {
            "required": True,
            "type": "integer_string",
            "trim": True,
            "pattern": AGE_PATTERN_STR,
            "min": AGE_MIN,
            "max": AGE_MAX,
            "description": "Số nguyên từ 13 đến 120 (chỉ gồm chữ số ASCII 0–9).",
        },
        "password": {
            "required": True,
            "type": "string",
            "trim": False,
            "min_length": PASSWORD_MIN_LEN,
            "max_length": PASSWORD_MAX_LEN,
            "reject_whitespace_only": True,
            "description": "8–128 ký tự, không chỉ gồm khoảng trắng và không chứa ký tự NUL.",
        },
    },
    "boundary": {
        "client_format_checks": [
            "Định dạng regex cho username, email, age",
            "Độ dài và ràng buộc cơ bản cho email/password",
            "Phản hồi tức thì tại RAM (0 HTTP RTT) nhằm che giấu độ trễ WAN",
        ],
        "server_authoritative_checks": [
            "Giới hạn kích thước request (16 KB), kiểm tra Content-Type JSON và kiểu dữ liệu nghiêm ngặt",
            "Tái kiểm tra toàn bộ quy tắc format (Defense-in-Depth chống client tampering / bypass)",
            "Kiểm tra trùng lặp username trên Server (không lộ danh sách tài khoản về Client)",
            "Băm mật khẩu bằng PBKDF2-HMAC-SHA256 với salt ngẫu nhiên 16 byte",
        ],
    },
    "limits": {
        "max_request_bytes": app.config["MAX_CONTENT_LENGTH"],
        "max_simulated_wan_ms": MAX_SIMULATED_WAN_MS,
    },
}


def _add_error(
    errors: list[str],
    field_errors: dict[str, list[str]],
    field: str,
    message: str,
) -> None:
    errors.append(message)
    field_errors.setdefault(field, []).append(message)


def validate_server_format(data: dict[str, Any]) -> tuple[list[str], dict[str, list[str]], dict[str, Any]]:
    """Authoritative server-side schema, type, and format re-validation.

    Returns (errors, field_errors, normalized_fields).
    Never coerces None/bool/list/dict into strings to avoid validation bypasses.
    """
    errors: list[str] = []
    field_errors: dict[str, list[str]] = {}

    raw_username = data.get("username")
    raw_email = data.get("email")
    raw_age = data.get("age")
    raw_password = data.get("password")

    # 1. Username
    username = ""
    if not isinstance(raw_username, str):
        _add_error(errors, field_errors, "username", "Username phải là chuỗi văn bản hợp lệ.")
    else:
        username = raw_username.strip()
        if CONTROL_CHAR_RE.search(raw_username) or not USERNAME_RE.fullmatch(username):
            _add_error(
                errors,
                field_errors,
                "username",
                "Username phải từ 3–20 ký tự ASCII, bắt đầu bằng chữ cái (chỉ gồm chữ, số, _).",
            )

    # 2. Email
    email = ""
    if not isinstance(raw_email, str):
        _add_error(errors, field_errors, "email", "Email phải là chuỗi văn bản hợp lệ.")
    else:
        email = raw_email.strip()
        local_part = email.split("@", 1)[0] if "@" in email else ""
        if (
            len(email) > EMAIL_MAX_LEN
            or len(local_part) > EMAIL_LOCAL_MAX_LEN
            or CONTROL_CHAR_RE.search(raw_email)
            or ".." in email
            or local_part.startswith(".")
            or local_part.endswith(".")
            or not EMAIL_RE.fullmatch(email)
        ):
            _add_error(
                errors,
                field_errors,
                "email",
                "Email không đúng định dạng (VD: sv01@student.ptithcm.edu.vn, tối đa 254 ký tự).",
            )

    # 3. Age (allow string or JSON int, explicitly reject bool/float/None)
    age_val: int | None = None
    if isinstance(raw_age, bool):
        _add_error(errors, field_errors, "age", "Tuổi phải là số nguyên từ 13 đến 120.")
    elif isinstance(raw_age, int):
        age_val = raw_age
        if not (AGE_MIN <= age_val <= AGE_MAX):
            _add_error(errors, field_errors, "age", "Tuổi phải là số nguyên từ 13 đến 120.")
    elif isinstance(raw_age, str):
        age_str = raw_age.strip()
        if not AGE_RE.fullmatch(age_str):
            _add_error(errors, field_errors, "age", "Tuổi phải là số nguyên từ 13 đến 120 (chỉ chữ số 0–9).")
        else:
            age_val = int(age_str)
            if not (AGE_MIN <= age_val <= AGE_MAX):
                _add_error(errors, field_errors, "age", "Tuổi phải là số nguyên từ 13 đến 120.")
    else:
        _add_error(errors, field_errors, "age", "Tuổi phải là số nguyên từ 13 đến 120.")

    # 4. Password (do NOT strip leading/trailing spaces; preserve exact password bytes)
    password = ""
    if not isinstance(raw_password, str):
        _add_error(errors, field_errors, "password", "Mật khẩu phải là chuỗi văn bản hợp lệ.")
    else:
        password = raw_password
        if "\x00" in password:
            _add_error(errors, field_errors, "password", "Mật khẩu không được chứa ký tự NUL.")
        elif len(password) < PASSWORD_MIN_LEN or len(password) > PASSWORD_MAX_LEN:
            _add_error(
                errors,
                field_errors,
                "password",
                f"Mật khẩu phải từ {PASSWORD_MIN_LEN} đến {PASSWORD_MAX_LEN} ký tự.",
            )
        elif not password.strip():
            _add_error(
                errors,
                field_errors,
                "password",
                "Mật khẩu không được chỉ gồm khoảng trắng.",
            )

    normalized = {
        "username": username,
        "username_lower": username.lower(),
        "email": email,
        "age": age_val,
        "password": password,
    }
    return errors, field_errors, normalized


def parse_simulated_wan_ms() -> tuple[float, str | None]:
    """Read lab-only WAN latency simulation value from X-Simulated-WAN-Ms header."""
    if os.environ.get("ALLOW_WAN_SIMULATION", "1") != "1":
        return 0.0, None

    raw = request.headers.get("X-Simulated-WAN-Ms")
    if raw is None or raw.strip() == "":
        return 0.0, None

    try:
        value = float(raw)
    except ValueError:
        return 0.0, "Header X-Simulated-WAN-Ms phải là số hợp lệ."

    if not math.isfinite(value) or value < 0 or value > MAX_SIMULATED_WAN_MS:
        return 0.0, f"Header X-Simulated-WAN-Ms phải nằm trong khoảng 0–{int(MAX_SIMULATED_WAN_MS)} ms."

    return value, None


@app.errorhandler(RequestEntityTooLarge)
def handle_payload_too_large(_err: RequestEntityTooLarge):
    return jsonify(
        ok=False,
        validation_stage="server_transport",
        errors=[f"Payload vượt quá giới hạn {app.config['MAX_CONTENT_LENGTH']} bytes."],
        field_errors={},
        server_cpu_ms=0.0,
        simulated_wan_ms=0.0,
    ), 413


@app.after_request
def apply_security_and_cache_headers(resp):
    # Security hardening headers (OWASP baseline)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )
    # Cache policy: never cache API responses; static assets (shipped JS/CSS) may be cached
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    elif request.path.startswith("/static/"):
        resp.headers["Cache-Control"] = "public, max-age=3600"
    else:
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def api_health():
    return jsonify(status="ok", service="int1405-lab01-latency-hiding")


@app.get("/api/rules")
def api_rules():
    return jsonify(VALIDATION_POLICY)


@app.post("/api/register")
def api_register():
    raw_body = request.get_data(cache=True)
    request_bytes = len(raw_body)

    simulated_wan_ms, wan_err = parse_simulated_wan_ms()
    if wan_err is not None:
        return jsonify(
            ok=False,
            validation_stage="server_transport",
            errors=[wan_err],
            field_errors={},
            server_cpu_ms=0.0,
            simulated_wan_ms=0.0,
            request_bytes=request_bytes,
        ), 400

    # Simulate uplink leg (client -> server) of WAN RTT if enabled for demo
    if simulated_wan_ms > 0:
        time.sleep((simulated_wan_ms / 2.0) / 1000.0)

    # Start high-resolution CPU timer strictly around server validation & hashing
    t0 = time.perf_counter_ns()

    if not request.is_json:
        server_cpu_ms = (time.perf_counter_ns() - t0) / 1_000_000.0
        if simulated_wan_ms > 0:
            time.sleep((simulated_wan_ms / 2.0) / 1000.0)
        return jsonify(
            ok=False,
            validation_stage="server_transport",
            errors=["Content-Type phải là application/json."],
            field_errors={},
            server_cpu_ms=round(server_cpu_ms, 4),
            simulated_wan_ms=simulated_wan_ms,
            request_bytes=request_bytes,
        ), 415

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        server_cpu_ms = (time.perf_counter_ns() - t0) / 1_000_000.0
        if simulated_wan_ms > 0:
            time.sleep((simulated_wan_ms / 2.0) / 1000.0)
        return jsonify(
            ok=False,
            validation_stage="server_transport",
            errors=["JSON body phải là một object hợp lệ ({username, email, age, password})."],
            field_errors={},
            server_cpu_ms=round(server_cpu_ms, 4),
            simulated_wan_ms=simulated_wan_ms,
            request_bytes=request_bytes,
        ), 400

    # Authoritative format re-validation (ignores any client claims or bypass headers)
    errors, field_errors, normalized = validate_server_format(data)
    validation_stage = "server_format"

    # Authoritative business check (cannot safely run offline on client)
    if not errors and normalized["username_lower"] in TAKEN_USERS:
        validation_stage = "server_authoritative"
        _add_error(
            errors,
            field_errors,
            "username",
            f"Username '{normalized['username']}' đã tồn tại trên hệ thống (chỉ Server kiểm tra được).",
        )

    # Hash valid password with PBKDF2-HMAC-SHA256 + 16-byte CSPRNG salt
    # Note: OWASP recommends >= 600,000 iterations (or Argon2id) in production.
    if not errors:
        validation_stage = "accepted"
        hashlib.pbkdf2_hmac(
            "sha256",
            normalized["password"].encode("utf-8"),
            os.urandom(16),
            100_000,
        )

    server_cpu_ms = (time.perf_counter_ns() - t0) / 1_000_000.0

    # Simulate downlink leg (server -> client) of WAN RTT if enabled for demo
    if simulated_wan_ms > 0:
        time.sleep((simulated_wan_ms / 2.0) / 1000.0)

    if errors:
        return jsonify(
            ok=False,
            validation_stage=validation_stage,
            errors=errors,
            field_errors=field_errors,
            server_cpu_ms=round(server_cpu_ms, 4),
            simulated_wan_ms=simulated_wan_ms,
            request_bytes=request_bytes,
        ), 400

    return jsonify(
        ok=True,
        validation_stage=validation_stage,
        message="Đăng ký thành công (đã tái xác thực + băm PBKDF2-HMAC-SHA256 100,000 vòng trên Server)!",
        server_cpu_ms=round(server_cpu_ms, 4),
        simulated_wan_ms=simulated_wan_ms,
        request_bytes=request_bytes,
    ), 200


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG") == "1"
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    print("\n============================================================")
    print("  INT1405 - Lecture 01: Client-Server Split Layout")
    print("  SV: Nguyễn Quốc Dương (N23DCCN150)")
    print(f"  Server chạy tại: http://{host}:{port}  (debug={debug_mode})")
    print("============================================================\n")
    app.run(host=host, port=port, debug=debug_mode)
