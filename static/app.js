"use strict";

/*
 * Shipped Client-Side Validation & Measurement Harness
 * INT1405 Hệ thống Phân tán — Lecture 01 (Client-Server Split Layout)
 * Cached by browser (Cache-Control: public, max-age=3600) so validation code
 * is downloaded once and reused across submissions to hide WAN latency.
 */

const USERNAME_RE = /^[A-Za-z][A-Za-z0-9_]{2,19}$/;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;
const AGE_RE = /^[0-9]{1,3}$/;
const CONTROL_CHAR_RE = /[\x00-\x1f\x7f]/;

const EMAIL_MAX_LEN = 254;
const EMAIL_LOCAL_MAX_LEN = 64;
const AGE_MIN = 13;
const AGE_MAX = 120;
const PASSWORD_MIN_LEN = 8;
const PASSWORD_MAX_LEN = 128;

const textEncoder = new TextEncoder();

const SAMPLES = {
  invalid: {
    username: "ab",
    email: "sai-email",
    age: "9",
    password: "123",
  },
  taken: {
    username: "admin",
    email: "admin@student.ptithcm.edu.vn",
    age: "22",
    password: "MatKhauManh123",
  },
  valid: {
    username: "sinh_vien_01",
    email: "n23dccn150@student.ptithcm.edu.vn",
    age: "21",
    password: "MatKhauManh123",
  },
};

let t1WrongMs = null;
let t2WrongMs = null;
let t1PayloadBytes = null;
let t1TotalBytes = null;

function utf8Bytes(str) {
  return textEncoder.encode(str).length;
}

function getSimulatedWanMs() {
  const raw = parseFloat(document.getElementById("wanSelect").value);
  return Number.isFinite(raw) && raw >= 0 ? raw : 0;
}

function onNetworkModeChange() {
  const ms = getSimulatedWanMs();
  const badge = document.getElementById("networkBadge");
  if (ms > 0) {
    badge.className = "network-badge badge-wan";
    badge.textContent = `WAN Simulation: ${ms} ms RTT`;
  } else {
    badge.className = "network-badge badge-lan";
    badge.textContent = "Localhost thuần: 0 ms delay";
  }
}

function fillSample(task, mode) {
  const s = SAMPLES[mode];
  if (!s) return;
  document.getElementById(`u${task}`).value = s.username;
  document.getElementById(`e${task}`).value = s.email;
  document.getElementById(`a${task}`).value = s.age;
  document.getElementById(`p${task}`).value = s.password;
  if (task === 2) {
    clearTask2FieldErrors();
  }
}

function readFormPayload(task) {
  return {
    username: document.getElementById(`u${task}`).value.trim(),
    email: document.getElementById(`e${task}`).value.trim(),
    age: document.getElementById(`a${task}`).value.trim(),
    password: document.getElementById(`p${task}`).value,
  };
}

function addFieldError(errors, fieldErrors, field, message) {
  errors.push(message);
  if (!fieldErrors[field]) fieldErrors[field] = [];
  fieldErrors[field].push(message);
}

/**
 * Mirrors server-side format validation rules exactly (validate_server_format in main.py).
 * Uniqueness checks and cryptographic hashing remain strictly on the Server.
 */
function validateClient(data) {
  const errors = [];
  const fieldErrors = {};

  if (typeof data.username !== "string" || CONTROL_CHAR_RE.test(data.username) || !USERNAME_RE.test(data.username.trim())) {
    addFieldError(
      errors,
      fieldErrors,
      "username",
      "Username phải từ 3–20 ký tự ASCII, bắt đầu bằng chữ cái (chỉ gồm chữ, số, _)."
    );
  }

  const email = typeof data.email === "string" ? data.email.trim() : "";
  const localPart = email.includes("@") ? email.split("@", 1)[0] : "";
  if (
    typeof data.email !== "string" ||
    email.length > EMAIL_MAX_LEN ||
    localPart.length > EMAIL_LOCAL_MAX_LEN ||
    CONTROL_CHAR_RE.test(data.email) ||
    email.includes("..") ||
    localPart.startsWith(".") ||
    localPart.endsWith(".") ||
    !EMAIL_RE.test(email)
  ) {
    addFieldError(
      errors,
      fieldErrors,
      "email",
      "Email không đúng định dạng (VD: sv01@student.ptithcm.edu.vn, tối đa 254 ký tự)."
    );
  }

  const ageStr = typeof data.age === "string" ? data.age.trim() : "";
  if (!AGE_RE.test(ageStr)) {
    addFieldError(errors, fieldErrors, "age", "Tuổi phải là số nguyên từ 13 đến 120 (chỉ chữ số 0–9).");
  } else {
    const ageVal = Number(ageStr);
    if (ageVal < AGE_MIN || ageVal > AGE_MAX) {
      addFieldError(errors, fieldErrors, "age", "Tuổi phải là số nguyên từ 13 đến 120.");
    }
  }

  if (typeof data.password !== "string" || data.password.includes("\x00")) {
    addFieldError(errors, fieldErrors, "password", "Mật khẩu không hợp lệ (chứa ký tự NUL).");
  } else if (data.password.length < PASSWORD_MIN_LEN || data.password.length > PASSWORD_MAX_LEN) {
    addFieldError(
      errors,
      fieldErrors,
      "password",
      `Mật khẩu phải từ ${PASSWORD_MIN_LEN} đến ${PASSWORD_MAX_LEN} ký tự.`
    );
  } else if (data.password.trim().length === 0) {
    addFieldError(errors, fieldErrors, "password", "Mật khẩu không được chỉ gồm khoảng trắng.");
  }

  return { errors, fieldErrors };
}

function clearTask2FieldErrors() {
  const map = { username: "u2", email: "e2", age: "a2", password: "p2" };
  Object.entries(map).forEach(([field, inputId]) => {
    document.getElementById(inputId).classList.remove("is-invalid");
    document.getElementById(`err-${field}`).textContent = "";
  });
}

function renderTask2FieldErrors(fieldErrors) {
  clearTask2FieldErrors();
  const map = { username: "u2", email: "e2", age: "a2", password: "p2" };
  Object.entries(map).forEach(([field, inputId]) => {
    const msgs = fieldErrors[field];
    if (msgs && msgs.length > 0) {
      document.getElementById(inputId).classList.add("is-invalid");
      document.getElementById(`err-${field}`).textContent = msgs[0];
    }
  });
}

/**
 * Repeats validateClient() N times to overcome browser performance.now() coarsening.
 */
function measureLocalValidation(payload) {
  const ITERATIONS = 1000;
  let result = { errors: [], fieldErrors: {} };
  const t0 = performance.now();
  for (let i = 0; i < ITERATIONS; i++) {
    result = validateClient(payload);
  }
  const singleMs = (performance.now() - t0) / ITERATIONS;
  return { ...result, singleMs };
}

function updateVisualDelta() {
  if (t1WrongMs === null || t2WrongMs === null) return;

  const diff = Math.max(0, t1WrongMs - t2WrongMs);
  const speedup = t2WrongMs > 0 ? Math.round(t1WrongMs / t2WrongMs) : "∞";
  const pctSaved = t1WrongMs > 0 ? ((diff / t1WrongMs) * 100).toFixed(2) : "0.00";

  document.getElementById("statT1").textContent = `${t1WrongMs.toFixed(2)} ms`;
  document.getElementById("statT2").textContent = `${t2WrongMs.toFixed(4)} ms`;
  document.getElementById("statDiff").textContent = `-${diff.toFixed(2)} ms (${pctSaved}%)`;
  document.getElementById("statSpeedup").textContent = `${speedup}x nhanh hơn`;
  document.getElementById("statBytes").textContent =
    t1TotalBytes !== null ? `${t1TotalBytes} B (JSON)` : "0 B";

  const maxMs = Math.max(t1WrongMs, 1);
  const pct1 = Math.min(100, Math.max(8, (t1WrongMs / maxMs) * 100));
  const pct2 = Math.min(100, Math.max(2, (t2WrongMs / maxMs) * 100));

  const bar1 = document.getElementById("barT1");
  const bar2 = document.getElementById("barT2");
  bar1.style.width = `${pct1}%`;
  bar1.textContent = `${t1WrongMs.toFixed(2)} ms (Chờ khứ hồi HTTP RTT)`;
  bar2.style.width = `${pct2}%`;
  bar2.textContent = "";
  document.getElementById("barT2Text").textContent =
    `${t2WrongMs.toFixed(4)} ms (${(t2WrongMs * 1000).toFixed(1)} µs tại RAM — 0 HTTP Request)`;
}

function setAllActionButtonsDisabled(disabled) {
  ["btn1", "btn2", "btnTamper", "btnAuto"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.disabled = disabled;
  });
}

async function sendHttpRequest(payload, logEl, options = {}) {
  const { recordTask1 = false, disableButton = null, isTamper = false } = options;
  if (disableButton) disableButton.disabled = true;

  const wanMs = getSimulatedWanMs();
  const bodyJson = JSON.stringify(payload);
  const reqBodyBytes = utf8Bytes(bodyJson);

  logEl.className = "log";
  logEl.textContent = `[Đang gửi POST /api/register qua mạng (WAN sim: ${wanMs} ms)...]`;

  const t0 = performance.now();
  try {
    const headers = {
      "Content-Type": "application/json",
      "X-Simulated-WAN-Ms": String(wanMs),
    };
    if (isTamper) {
      headers["X-Client-Bypass"] = "1";
    }

    const res = await fetch("/api/register", {
      method: "POST",
      headers,
      body: bodyJson,
      cache: "no-store",
    });
    const rawText = await res.text();
    const totalRtt = performance.now() - t0;
    const respBodyBytes = utf8Bytes(rawText);
    const data = JSON.parse(rawText);
    const netOverhead = Math.max(0, totalRtt - (data.server_cpu_ms || 0));

    if (!data.ok) {
      logEl.className = isTamper ? "log log-warn" : "log log-err";
      if (recordTask1 && data.validation_stage === "server_format") {
        t1WrongMs = totalRtt;
        t1PayloadBytes = reqBodyBytes;
        t1TotalBytes = reqBodyBytes + respBodyBytes;
        updateVisualDelta();
      }
      const tag = isTamper
        ? `HTTP ${res.status} - SERVER CHẶN REQUEST GIẢ MẠO (TAMPER BYPASS)`
        : `HTTP ${res.status} - SERVER TỪ CHỐI (${data.validation_stage})`;
      logEl.textContent =
        `[${tag}]\n` +
        `• Tổng RTT khứ hồi     : ${totalRtt.toFixed(2)} ms\n` +
        `• Mạng & HTTP overhead : ${netOverhead.toFixed(2)} ms (WAN sim: ${wanMs} ms)\n` +
        `• Server CPU xử lý     : ${(data.server_cpu_ms || 0).toFixed(4)} ms\n` +
        `• Kích thước JSON      : gửi ${reqBodyBytes} B + nhận ${respBodyBytes} B = ${reqBodyBytes + respBodyBytes} B (+ HTTP headers)\n` +
        `• Chi tiết lỗi         :\n  - ${data.errors.join("\n  - ")}`;
      return { totalRtt, reqBodyBytes, respBodyBytes, ok: false, data };
    }

    logEl.className = "log log-ok";
    logEl.textContent =
      `[HTTP ${res.status} - ĐĂNG KÝ THÀNH CÔNG (${data.validation_stage})]\n` +
      `• Tổng RTT khứ hồi     : ${totalRtt.toFixed(2)} ms\n` +
      `• Mạng & HTTP overhead : ${netOverhead.toFixed(2)} ms (WAN sim: ${wanMs} ms)\n` +
      `• Server CPU (PBKDF2)  : ${(data.server_cpu_ms || 0).toFixed(3)} ms\n` +
      `• Kích thước JSON      : gửi ${reqBodyBytes} B + nhận ${respBodyBytes} B = ${reqBodyBytes + respBodyBytes} B\n` +
      `• Trạng thái           : ${data.message}`;
    return { totalRtt, reqBodyBytes, respBodyBytes, ok: true, data };
  } catch (err) {
    logEl.className = "log log-err";
    logEl.textContent = `[LỖI KẾT NỐI MẠNG]: ${err.message}`;
    return null;
  } finally {
    if (disableButton) disableButton.disabled = false;
  }
}

async function runAutoBenchmark() {
  const btnAuto = document.getElementById("btnAuto");
  const originalLabel = btnAuto.textContent;
  setAllActionButtonsDisabled(true);
  btnAuto.textContent = "Đang chạy benchmark 10 vòng...";

  const N = 10;
  let sumT1 = 0;
  let sumT2 = 0;
  let sumReqBytes = 0;
  let sumRespBytes = 0;
  let completed = 0;
  const badPayload = SAMPLES.invalid;

  for (let i = 0; i < N; i++) {
    const r = await sendHttpRequest(badPayload, document.getElementById("res1"), {
      recordTask1: false,
      disableButton: null,
    });
    if (r) {
      sumT1 += r.totalRtt;
      sumReqBytes += r.reqBodyBytes;
      sumRespBytes += r.respBodyBytes;
      completed += 1;
    }
    const local = measureLocalValidation(badPayload);
    sumT2 += local.singleMs;
  }

  if (completed > 0) {
    t1WrongMs = sumT1 / completed;
    t2WrongMs = sumT2 / N;
    t1PayloadBytes = Math.round(sumReqBytes / completed);
    t1TotalBytes = Math.round((sumReqBytes + sumRespBytes) / completed);

    document.getElementById("res1").className = "log log-err";
    document.getElementById("res1").textContent =
      `[BENCHMARK TRUNG BÌNH ${completed} VÒNG - DỮ LIỆU SAI]\n` +
      `• Task 1 RTT trung bình : ${t1WrongMs.toFixed(2)} ms\n` +
      `• JSON payload TB/lần   : gửi ${t1PayloadBytes} B, tổng ${t1TotalBytes} B (+ HTTP headers)\n` +
      `• HTTP Requests đã tốn  : ${completed} requests`;

    document.getElementById("res2").className = "log log-err";
    document.getElementById("res2").textContent =
      `[BENCHMARK TRUNG BÌNH ${N} VÒNG - DỮ LIỆU SAI]\n` +
      `• Task 2 Local JS TB    : ${t2WrongMs.toFixed(4)} ms (${(t2WrongMs * 1000).toFixed(1)} µs)\n` +
      `• JSON payload TB/lần   : 0 B (0 HTTP Request)\n` +
      `• Băng thông tiết kiệm  : 100% payload HTTP cho lỗi định dạng`;

    updateVisualDelta();
  }

  btnAuto.textContent = originalLabel;
  setAllActionButtonsDisabled(false);
}

async function loadPolicySummary() {
  const el = document.getElementById("policySummary");
  if (!el) return;
  try {
    const res = await fetch("/api/rules", { cache: "no-store" });
    const policy = await res.json();
    el.textContent =
      `Contract v${policy.version} từ GET /api/rules — Giới hạn request: ${policy.limits.max_request_bytes} B, ` +
      `WAN sim tối đa: ${policy.limits.max_simulated_wan_ms} ms. ` +
      `Client chỉ kiểm tra format; Server tái kiểm tra toàn bộ + uniqueness + PBKDF2.`;
  } catch (_err) {
    el.textContent = "Không tải được metadata từ GET /api/rules.";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("wanSelect").addEventListener("change", onNetworkModeChange);

  // Sample preset buttons
  document.querySelectorAll("[data-fill-task]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const task = Number(btn.dataset.fillTask);
      const mode = btn.dataset.fillMode;
      fillSample(task, mode);
    });
  });

  // Clear field errors on typing in Task 2
  ["u2", "e2", "a2", "p2"].forEach((id) => {
    document.getElementById(id).addEventListener("input", () => {
      document.getElementById(id).classList.remove("is-invalid");
      const fieldMap = { u2: "username", e2: "email", a2: "age", p2: "password" };
      document.getElementById(`err-${fieldMap[id]}`).textContent = "";
    });
  });

  // Task 1: Traditional (always sends to server)
  document.getElementById("form1").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = readFormPayload(1);
    await sendHttpRequest(payload, document.getElementById("res1"), {
      recordTask1: true,
      disableButton: document.getElementById("btn1"),
    });
  });

  // Task 2: Latency Hiding (local JS check first)
  document.getElementById("form2").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = readFormPayload(2);
    const logEl = document.getElementById("res2");
    const local = measureLocalValidation(payload);

    if (local.errors.length > 0) {
      renderTask2FieldErrors(local.fieldErrors);
      t2WrongMs = local.singleMs;
      updateVisualDelta();
      logEl.className = "log log-err";
      logEl.textContent =
        `[INSTANT LOCAL FEEDBACK - CHẶN TẠI TRÌNH DUYỆT (0 HTTP REQUEST)]\n` +
        `• Thời gian thực thi JS : ${local.singleMs.toFixed(4)} ms (${(local.singleMs * 1000).toFixed(1)} µs)\n` +
        `• Băng thông JSON tốn   : 0 Bytes (không mở kết nối mạng)\n` +
        `• Chi tiết lỗi định dạng:\n  - ${local.errors.join("\n  - ")}`;
      return;
    }

    clearTask2FieldErrors();
    await sendHttpRequest(payload, logEl, {
      recordTask1: false,
      disableButton: document.getElementById("btn2"),
    });
  });

  // Security demonstration: deliberately bypass validateClient() like curl/Postman
  document.getElementById("btnTamper").addEventListener("click", async () => {
    clearTask2FieldErrors();
    const payload = readFormPayload(2);
    await sendHttpRequest(payload, document.getElementById("res2"), {
      recordTask1: false,
      disableButton: document.getElementById("btnTamper"),
      isTamper: true,
    });
  });

  // Task 3 benchmark
  document.getElementById("btnAuto").addEventListener("click", runAutoBenchmark);

  onNetworkModeChange();
  loadPolicySummary();
});
