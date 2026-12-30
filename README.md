# INT1405 — Lecture 01: Client-Server Form-Validation Split Layout

> **Bài nộp Chương 1 (Lecture 01)** — Kiến trúc phân tách Client–Server nhằm che giấu độ trễ mạng WAN (*Latency Hiding*), bảo toàn trải nghiệm phản hồi tức thì (*The Illusion of One*) và đảm bảo tái xác thực bảo mật phía Server.

---

## (A) Thông tin hành chính

| Mục | Thông tin |
| :--- | :--- |
| **Trường / Khoa** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông – Phân viện Thành phố Hồ Chí Minh (PTITHCM) |
| **Môn học phần** | `INT1405` — Hệ thống Phân tán |
| **Họ và tên sinh viên** | Nguyễn Quốc Dương |
| **Mã sinh viên** | `N23DCCN150` |
| **Email trường cung cấp** | `n23dccn150@student.ptithcm.edu.vn` |
| **Tài khoản GitHub** | `duongnqq` (email: `n23dccn150@student.ptithcm.edu.vn`) |
| **Giảng viên chia sẻ truy cập** | `lehathanh@ptithcm.edu.vn` |

---

## (B) Mô tả bài tập

### 1. Thông tin bài tập theo chương
* **Chương / Bài giảng:** Chương 1 — **Lecture 01: The Illusion of One — An Overview of Distributed Systems (Principles, Architectures, and Paradigms)** *(dựa trên Tanenbaum & van Steen, Chapters 1 & 2)*.

### 2. Đầy đủ mô tả bài tập như đã giao

| Lecture | Title | Type / Tech | Prompt | Deliverables | Rubric | Weight | Points |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| **Lecture 01** | **Client-Server Form-Validation Split Layout** | Architecture / Web (JS + HTTP) | Design a client-server split architecture offloading input validation to the client to hide WAN latency. | Architecture diagram, latency-hiding rationale, client/server interface split. | • **Architecture & Latency-Hiding Rationale (40%):** Clear justification of client-side validation to minimize synchronous RTTs.<br>• **Client-Server Split & Interface Design (35%):** Well-defined boundary between client validation and server authoritative checks.<br>• **Edge-Case & Security Considerations (25%):** Addresses server-side re-validation to prevent client tampering. | 100.0% | 10 |

**Nội dung thực hành & ôn tập kèm theo trong Slide Lecture 01:**
* **Slide 21 — Practical Lab: Architecting Latency Hiding**
  * *The Mission:* Design and implement a client-server split layout to intentionally hide WAN latency, sustaining *The Illusion of One*.
  * **Task 1:** Build a server-side registration form. Observe the round-trip latency penalty upon submitting faulty data.
  * **Task 2:** Ship code to the client (JavaScript) to validate data formatting locally before transmission.
  * **Task 3:** Measure and map the performance delta. Document which of Peter Deutsch's 8 False Assumptions your local validation mitigates.
* **Slide 20 — The Apprentice's Test: Concept Review** (4 câu hỏi ôn tập — xem lời giải chi tiết trong [REPORT.md](REPORT.md)).

---

## Sơ đồ kiến trúc tổng quan

![Sơ đồ kiến trúc Traditional Server-Only Validation và Split Client-Server Latency Hiding](static/architecture.svg)

```mermaid
sequenceDiagram
    autonumber
    participant U as User Browser (Client)
    participant JS as static/app.js (Cached Validation)
    participant S as Flask Server (main.py)

    Note over U,S: Task 1 — Traditional Network (Server-Only)
    U->>S: POST /api/register (invalid JSON) [~75 ms uplink]
    S-->>U: HTTP 400 server_format [~75 ms downlink]
    Note over U,S: Chịu đủ 1 vòng RTT (~157.9 ms) + tốn 1137 B JSON

    Note over U,S: Task 2 — Split Layout (Latency Hiding)
    U->>JS: Submit form (invalid input)
    JS-->>U: Instant Local Feedback (~0.0038 ms, 0 HTTP RTT, 0 B)

    Note over U,S: Dữ liệu đúng định dạng hoặc bị Tamper/curl bypass
    U->>S: POST /api/register (valid format OR bypassed)
    S->>S: 16KB cap -> JSON/type check -> Full re-validation
    S->>S: Uniqueness check (server-only, e.g. 'admin')
    S->>S: PBKDF2-HMAC-SHA256 (100,000 rounds, 16B salt)
    S-->>U: HTTP 400 (server_format / server_authoritative) hoặc HTTP 200
```

---

## Cấu trúc mã nguồn

```text
lab1/
├── main.py                       # Flask server: authoritative validation, /api/register, /api/rules, /api/health
├── requirements.txt              # Phụ thuộc Python (Flask>=3.0.0,<4.0.0)
├── templates/
│   └── index.html                # Giao diện so sánh Task 1, Task 2, Security Tamper Demo & Task 3
├── static/
│   ├── architecture.svg          # Sơ đồ kiến trúc so sánh Traditional vs. Split Layout
│   ├── style.css                 # Giao diện responsive (không inline CSS, tuân thủ CSP strict)
│   └── app.js                    # Mã JS ship về Client (cache 1 giờ), đo RTT/local JS/bytes thực tế
├── data/
│   └── sample_payloads.json      # Dữ liệu mẫu kiểm thử (hợp lệ, lỗi format, trùng 'admin', edge cases, tamper)
├── tests/
│   └── test_validation.py        # 13 unit/security/parity tests (kiểm tra đồng nhất Python & Node JS)
├── screenshots/                  # Ảnh chụp màn hình thực tế từ Chrome trên server cục bộ
│   ├── 01_overview_architecture.png
│   ├── 02_wan_150ms_comparison.png
│   ├── 03_wan_150ms_benchmark_and_fallacies.png
│   ├── 04_server_authoritative_and_valid.png
│   ├── 05_security_tamper_bypass.png
│   └── 06_localhost_0ms_benchmark.png
├── README.md                     # Tài liệu nộp bài (nhóm A + B, cài đặt, chạy, ảnh minh chứng)
└── REPORT.md                     # Báo cáo chi tiết theo Rubric 40/35/25 & lời giải Slide 20–21
```

---

## Hướng dẫn cài đặt và thực thi

### Yêu cầu môi trường
* **Python:** 3.10 trở lên (đã kiểm thử với `Python 3.14.0`).
* **Trình duyệt web hiện đại:** Chrome / Edge / Firefox.
* **Tùy chọn (để chạy kiểm thử đồng nhất JS–Python):** `Node.js` (đã kiểm thử với `v24.14.0`).

### 1. Cài đặt phụ thuộc

**Trên Windows (PowerShell):**
```powershell
git clone <DUONG_DAN_REPO_CUA_BAN>
cd lab1
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Trên Linux / macOS (Bash):**
```bash
git clone <DUONG_DAN_REPO_CUA_BAN>
cd lab1
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Chạy chương trình Web Demo
```powershell
python main.py
```
Mở trình duyệt tại địa chỉ: **`http://127.0.0.1:5000`**

Biến môi trường tùy chọn:
* `HOST` (mặc định `127.0.0.1`), `PORT` (mặc định `5000`).
* `FLASK_DEBUG=1` (chỉ bật khi debug cục bộ; mặc định tắt để đảm bảo an toàn).
* `ALLOW_WAN_SIMULATION=0` (tắt hoàn toàn header `X-Simulated-WAN-Ms` khi triển khai production).

### 3. Kịch bản trải nghiệm trên giao diện
1. **Task 1 vs. Task 2 (Dữ liệu sai, WAN 150 ms):** Chọn `Mạng WAN thực tế (~150 ms RTT)` → bấm **Submit Task 1** (chờ ~158 ms, tốn 1137 B JSON) rồi bấm **Submit Task 2** (chặn ngay tại trình duyệt trong ~0.0038 ms, 0 HTTP request, 0 B JSON).
2. **Task 3 (Benchmark 10 vòng & 8 Giả định sai):** Bấm **Chạy benchmark tự động 10 vòng (Dữ liệu sai)** để xem trung bình RTT, Delta, Speedup, dung lượng JSON tiết kiệm và thanh so sánh trực quan cùng bảng 8 Fallacies (Slide 9).
3. **Ranh giới thẩm quyền Server (`admin`):** Ở Task 2 bấm **Mẫu TRÙNG (admin)** → **Submit Task 2**: dữ liệu qua được kiểm tra định dạng ở Client nhưng Server từ chối với HTTP 400 (`validation_stage: "server_authoritative"`).
4. **Kiểm chứng chống giả mạo Client (Defense-in-Depth):** Ở Task 2 bấm **Mẫu SAI** → **Bypass Client (Tamper POST)**: bỏ qua JS cục bộ gửi thẳng JSON sai lên Server; Server vẫn tái kiểm tra và chặn với HTTP 400 (`server_format`).
5. **Chế độ Localhost thuần (0 ms):** Chuyển dropdown sang `Localhost thuần (0 ms delay)` và chạy benchmark 10 vòng để quan sát độ trễ loopback/TCP stack thực tế (không dùng `time.sleep()`).

### 4. Kiểm thử tự động & kiểm thử API bằng `curl`

**Chạy bộ kiểm thử tự động (13 test cases — bao gồm parity giữa `static/app.js` và `main.py`):**
```powershell
python -m unittest discover -s tests -v
```
Kết quả thực tế: `Ran 13 tests in 2.064s — OK`

**Kiểm tra lint & cú pháp JS (nếu có cài đặt):**
```powershell
python -m ruff check main.py tests/test_validation.py
node --check static/app.js
```

**Kiểm thử bỏ qua Client bằng `curl` (trong khi `python main.py` đang chạy):**
```powershell
# 1. Payload sai kiểu JSON (null / bool) giả lập tamper
curl.exe -i -X POST http://127.0.0.1:5000/api/register `
  -H "Content-Type: application/json" `
  -H "X-Client-Bypass: 1" `
  -d "{\"username\":null,\"email\":\"bad\",\"age\":true,\"password\":\"123\"}"

# 2. Xem hợp đồng quy tắc xác thực (Policy vs Mechanism)
curl.exe http://127.0.0.1:5000/api/rules
```

---

## Tóm tắt kết quả đo thực tế (Chrome trên máy cá nhân)

| Kịch bản đo | Task 1 (Server-Only) | Task 2 (Split Layout) | Chênh lệch (Delta) |
| :--- | :---: | :---: | :---: |
| **WAN 150 ms — 1 lần gửi sai** | `157.90 ms` (`1137 B` JSON) | `0.0038 ms` / `3.8 µs` (`0 B`) | Tiết kiệm `157.90 ms` (`100.00%`), `41,553×` |
| **WAN 150 ms — TB 10 vòng sai** | `157.00 ms` (`1137 B` JSON, 10 req) | `0.0008 ms` / `0.8 µs` (`0 B`, 0 req) | Tiết kiệm `157.00 ms` (`100.00%`), `196,250×` |
| **Localhost 0 ms — TB 10 vòng sai** | `5.47 ms` (`1135 B` JSON, 10 req) | `0.0010 ms` / `1.0 µs` (`0 B`, 0 req) | Tiết kiệm `5.47 ms` (`99.98%`), `5,525×` |
| **Task 2 với `admin` (trùng lặp)** | — | `156.10 ms` (`HTTP 400 server_authoritative`, `525 B`) | Bắt buộc kiểm tra phía Server |
| **Task 1 với `sinh_vien_01` (hợp lệ)** | `225.80 ms` (`HTTP 200`, PBKDF2 `68.312 ms`, `386 B`) | — | Server băm mật khẩu an toàn |
| **Bypass Client (Tamper POST sai)** | — | `161.50 ms` (`HTTP 400 server_format`, `1136 B`) | Server tái xác thực thành công |

*(Ghi chú: Giá trị `0.0008–0.0038 ms` là thời gian thực thi trung bình của hàm `validateClient()` qua 1.000 vòng lặp để vượt giới hạn làm tròn `performance.now()` của trình duyệt; chưa tính thời gian vẽ lại DOM vài micro-giây. Chi tiết đầy đủ và phân tích sai số xem tại [REPORT.md](REPORT.md).)*

---

## Ảnh chụp màn hình minh chứng

### 1. Tổng quan giao diện, thông tin sinh viên và sơ đồ kiến trúc
![Tổng quan giao diện và sơ đồ kiến trúc](screenshots/01_overview_architecture.png)

### 2. So sánh trực tiếp Task 1 vs. Task 2 (WAN 150 ms, dữ liệu sai)
![So sánh Task 1 và Task 2 ở WAN 150 ms](screenshots/02_wan_150ms_comparison.png)

### 3. Benchmark 10 vòng (WAN 150 ms), biểu đồ độ trễ và bảng 8 giả định sai (Slide 9)
![Benchmark WAN 150 ms và bảng 8 giả định sai](screenshots/03_wan_150ms_benchmark_and_fallacies.png)

### 4. Đăng ký hợp lệ (HTTP 200, PBKDF2) & kiểm tra thẩm quyền Server (`admin`, HTTP 400)
![Kiểm tra thẩm quyền Server và đăng ký hợp lệ](screenshots/04_server_authoritative_and_valid.png)

### 5. Kiểm chứng bảo mật: Bypass Client (Tamper POST) bị Server từ chối HTTP 400
![Chứng minh Server tái xác thực khi bypass Client](screenshots/05_security_tamper_bypass.png)

### 6. Benchmark 10 vòng ở Localhost thuần (0 ms delay — đo TCP/loopback thật)
![Benchmark Localhost 0 ms](screenshots/06_localhost_0ms_benchmark.png)

---

## Báo cáo kỹ thuật đầy đủ
Xem phân tích chi tiết theo từng tiêu chí Rubric (`40% / 35% / 25%`), hợp đồng giao tiếp API, các trường hợp biên, bảo mật, và lời giải 4 câu hỏi ôn tập Concept Review (Slide 20) trong **[REPORT.md](REPORT.md)**.
