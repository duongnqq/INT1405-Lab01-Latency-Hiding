# BÁO CÁO KỸ THUẬT — INT1405 HỆ THỐNG PHÂN TÁN
## LECTURE 01: CLIENT-SERVER FORM-VALIDATION SPLIT LAYOUT (LATENCY HIDING)

| Mục | Thông tin |
| :--- | :--- |
| **Trường / Khoa** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông – Phân viện TP.HCM |
| **Môn học phần** | `INT1405` — Hệ thống Phân tán |
| **Sinh viên** | Nguyễn Quốc Dương (`N23DCCN150`) — `n23dccn150@student.ptithcm.edu.vn` |
| **GitHub** | `duongnqq` (chia sẻ truy cập cho `lehathanh@ptithcm.edu.vn`) |
| **Bài tập** | Lecture 01 — Client-Server Form-Validation Split Layout (Architecture / Web: JS + HTTP) |
| **Trọng số Rubric** | Architecture & Latency-Hiding Rationale (**40%**) · Client-Server Split & Interface Design (**35%**) · Edge-Case & Security Considerations (**25%**) |

---

## PHẦN I: PHÂN TÍCH THIẾT KẾ THEO RUBRIC (100% — 10 ĐIỂM)

### 1. Architecture & Latency-Hiding Rationale (40%)

#### 1.1. Bối cảnh vật lý & cơ sở lý thuyết (Lecture 01 Slides 6 & 10)
* **Giới hạn tốc độ ánh sáng (Slide 6):** Độ trễ trên mạng diện rộng (WAN) bị chặn dưới bởi vật lý (ví dụ tín hiệu San Francisco ↔ Amsterdam chịu ngưỡng truyền tải ~35 ms chưa tính định tuyến, hàng đợi, TLS/TCP handshake). Do đó, không thể "làm biến mất" độ trễ vật lý khỏi mạng.
* **The Illusion of One (Slide 2):** Mục tiêu của hệ thống phân tán là khiến tập hợp nhiều máy tính độc lập hiển thị với người dùng như một hệ thống thống nhất, mượt mà. Theo nghiên cứu UX/HCI (Nielsen), phản hồi dưới ~100 ms mang lại cảm giác *tức thì*, còn độ trễ khứ hồi 150–300 ms qua WAN mỗi lần người dùng nhập sai khiến giao diện có cảm giác khựng rõ rệt.
* **Technique 1 — Latency Hiding (Slide 10):** Di chuyển phần tính toán phù hợp (ở đây là kiểm tra định dạng dữ liệu đầu vào) từ Server về phía Client bằng kỹ thuật **chuyển mã (*code shipping*)** — cụ thể là gửi tệp JavaScript `static/app.js` từ Server về trình duyệt và cache cục bộ.

#### 1.2. So sánh kiến trúc Traditional vs. Split Layout

![Sơ đồ kiến trúc Traditional Server-Only Validation và Split Client-Server Latency Hiding](static/architecture.svg)

* **Kiến trúc truyền thống (Task 1 — Server-Only Validation):**
  * Mọi lần nhấn Submit (kể cả lỗi hiển nhiên như username `"ab"`, email `"sai-email"`, tuổi `"9"`) đều buộc trình duyệt thực hiện **1 vòng HTTP RTT đồng bộ** lên `POST /api/register`.
  * Chi phí phát sinh cho **mỗi** lần sửa lỗi: $T_{\text{total}} = T_{\text{uplink}} + T_{\text{parse+validate}} + T_{\text{downlink}}$, cộng thêm băng thông hai chiều (~1.1 KB JSON chưa tính HTTP/TCP/TLS headers) và tải CPU Server.
* **Kiến trúc phân tách Client–Server (Task 2 — Latency Hiding Split Layout):**
  * Tệp `static/app.js` được tải về **một lần** và cache bằng header `Cache-Control: public, max-age=3600` (kèm query version `?v=1.0.0` để vô hiệu cache an toàn khi cập nhật quy tắc).
  * Nhờ khấu hao chi phí tải ban đầu qua nhiều lượt nhập liệu và nhiều trang web, **mọi** lần nhập sai định dạng đều bị chặn ngay tại RAM trình duyệt với:
    * **0 HTTP RTT đồng bộ** (phản hồi tức thì trong vài micro-giây).
    * **0 Byte payload JSON** gửi/nhận trên mạng.
    * **0 chu kỳ CPU Server** tiêu tốn cho dữ liệu rác.
  * Chỉ khi dữ liệu vượt qua tầng lọc định dạng cục bộ mới phát sinh **duy nhất 1 RTT** lên Server để kiểm tra thẩm quyền và thực hiện đăng ký.

#### 1.3. Lợi ích định lượng khi số lần sửa lỗi tăng ($k$ lần)
Với người dùng nhập sai $k$ lần trước khi nhập đúng 1 lần:
* **Traditional (Task 1):** Tốn $(k + 1)$ vòng RTT đồng bộ và $(k + 1)$ gói request/response.
* **Split Layout (Task 2):** Tốn **1 vòng RTT duy nhất** (cho lần hợp lệ cuối cùng) + 1 lần tải cache `app.js` được tái sử dụng cho hàng nghìn phiên. Độ trễ người dùng cảm nhận giảm đi $k \times \text{RTT}_{\text{WAN}}$.

#### 1.4. Giới hạn và đánh đổi của Client-Side Validation
* Không loại bỏ được RTT khi dữ liệu **đúng định dạng** nhưng thất bại ở **Server** (ví dụ `username = "admin"` đã tồn tại) hoặc khi đăng ký thành công (`PBKDF2`).
* Phát sinh chi phí duy trì tính nhất quán quy tắc (parity) giữa JavaScript và Python — giải pháp trong đồ án là mô tả hợp đồng tại `VALIDATION_POLICY` (`GET /api/rules`) và kiểm thử tự động song song bằng Node.js (`test_js_and_python_format_parity_via_node`).

---

### 2. Client-Server Split & Interface Design (35%)

#### 2.1. Ranh giới trách nhiệm giữa Client và Server

| Hạng mục kiểm tra / Xử lý | Client (`static/app.js`) | Server (`main.py`) | Lý do kiến trúc |
| :--- | :---: | :---: | :--- |
| Kiểm tra regex `username`, `email`, `age` | Có (UX) | **Có (Authoritative)** | Chặn lỗi nhanh tại Client; tái kiểm tra chống bypass ở Server |
| Kiểm tra độ dài `email` (≤ 254), `local-part` (≤ 64), `..` | Có (UX) | **Có (Authoritative)** | Ngăn input rác/bất thường trước khi gửi mạng |
| Kiểm tra `password` (8–128 ký tự, không toàn khoảng trắng, không NUL) | Có (UX) | **Có (Authoritative)** | Tránh gửi mật khẩu yếu và chặn DoS độ dài |
| Hiển thị lỗi từng ô inline & highlight `.is-invalid` | **Có** | — | Tối ưu trải nghiệm người dùng tức thì |
| Kiểm tra `Content-Type: application/json` & giới hạn 16 KB | — | **Chỉ Server** | Kiểm soát tầng giao vận HTTP, chống payload quá lớn |
| Kiểm tra kiểu JSON nghiêm ngặt (`dict`, chặn `null`/`bool`/`array`) | — | **Chỉ Server** | Client có thể bị giả mạo bằng `curl`/script |
| Kiểm tra trùng lặp `username` (`TAKEN_USERS` / DB `UNIQUE`) | **Không** | **Chỉ Server** | Không thể gửi toàn bộ danh sách user về Client (lộ dữ liệu, dung lượng lớn, sai lệch do race condition) |
| Băm mật khẩu `PBKDF2-HMAC-SHA256` (100k vòng + 16B salt) | **Không** | **Chỉ Server** | Tác vụ bảo mật & tiêu tốn CPU phải thực hiện trong vùng tin cậy |
| Chấp nhận header mô phỏng độ trễ `X-Simulated-WAN-Ms` | Gửi khi demo | Xác thực `0..1000` (tắt qua `ALLOW_WAN_SIMULATION=0`) | Tách bạch lớp mô phỏng Lab khỏi payload nghiệp vụ `{username, email, age, password}` |

#### 2.2. Thiết kế hợp đồng giao tiếp HTTP/JSON

1. **`GET /api/health`** → `200 OK`
   ```json
   { "status": "ok", "service": "int1405-lab01-latency-hiding" }
   ```
2. **`GET /api/rules`** → `200 OK` (`Cache-Control: no-store`)
   * Minh họa **nguyên lý tách Policy khỏi Mechanism (Slide 7)**: công bố quy tắc định dạng, ranh giới Client/Server và giới hạn kích thước mà **không làm lộ** danh sách `TAKEN_USERS` nội bộ.
3. **`POST /api/register`** (`Content-Type: application/json`, tối đa `16,384 bytes`, header tùy chọn `X-Simulated-WAN-Ms: 0..1000`)
   * **Request body (nghiệp vụ thuần):**
     ```json
     {
       "username": "sinh_vien_01",
       "email": "n23dccn150@student.ptithcm.edu.vn",
       "age": "21",
       "password": "MatKhauManh123"
     }
     ```
   * **Response khi bị từ chối (`400 Bad Request` / `413` / `415`):**
     ```json
     {
       "ok": false,
       "validation_stage": "server_format | server_authoritative | server_transport",
       "errors": ["..."],
       "field_errors": { "username": ["..."] },
       "server_cpu_ms": 0.0905,
       "simulated_wan_ms": 150.0,
       "request_bytes": 98
     }
     ```
   * **Response khi thành công (`200 OK`):**
     ```json
     {
       "ok": true,
       "validation_stage": "accepted",
       "message": "Đăng ký thành công (đã tái xác thực + băm PBKDF2-HMAC-SHA256 100,000 vòng trên Server)!",
       "server_cpu_ms": 68.312,
       "simulated_wan_ms": 150.0,
       "request_bytes": 110
     }
     ```

#### 2.3. Chính sách HTTP Cache tách biệt theo loại tài nguyên
* `/static/*` (`app.js`, `style.css`, `architecture.svg`): `Cache-Control: public, max-age=3600` (kèm query version `?v=1.0.0`) → tải một lần, tái sử dụng lâu dài để hiện thực hóa Latency Hiding.
* `/api/*`: `Cache-Control: no-store` → tránh cache sai dữ liệu đăng ký hoặc số liệu đo RTT.
* `/`: `Cache-Control: no-cache` → luôn kiểm tra phiên bản HTML mới nhất (trỏ tới asset `?v=x.y.z` mới).

---

### 3. Edge-Case & Security Considerations (25%)

#### 3.1. Tại sao Client-Side Validation KHÔNG phải ranh giới bảo mật
Client nằm hoàn toàn trong quyền kiểm soát của người dùng (trình duyệt DevTools, Proxy như Burp Suite, hoặc gọi thẳng API bằng `curl`/Postman). Do đó, trong kiến trúc **Defense-in-Depth**, Server xem mọi request là **không đáng tin cậy (untrusted)** và bỏ qua mọi cờ hiệu phía Client (ví dụ header `X-Client-Bypass: 1` được demo ngay trên nút **Bypass Client (Tamper POST)**).

#### 3.2. Danh sách các trường hợp biên & lỗ hổng đã được xử lý trong `main.py` và `tests/test_validation.py`

| Rủi ro / Edge Case | Cách khai thác / Tình huống | Cách xử lý trong `main.py` | Kiểm thử xác nhận |
| :--- | :--- | :--- | :--- |
| **Client Tampering / Bypass** | Gửi thẳng request xấu bằng `curl` hoặc nút *Bypass Client* | Server luôn chạy lại toàn bộ `validate_server_format()` | `test_bypass_header_never_skips_server_validation` |
| **Ép kiểu sai từ JSON (`null`, `bool`, `list`, `dict`)** | `str(None)` thành `"None"` (vô tình vượt regex username 4 ký tự!) | Kiểm tra `isinstance(val, str)` (riêng `age` cho phép `int` nhưng **chặn `bool`** vì `isinstance(True, int)` trong Python là `True`) | `test_all_sample_payloads`, `test_age_int_vs_bool_and_bounds` |
| **JSON body không phải object** | Gửi `[]`, `"hello"`, `123`, `null` gây crash `AttributeError` (HTTP 500) | Kiểm tra `isinstance(data, dict)`, trả `400 server_transport` | `test_non_object_json_returns_400` |
| **Sai `Content-Type`** | Gửi `application/x-www-form-urlencoded` | Kiểm tra `request.is_json`, trả `415 Unsupported Media Type` | `test_non_json_content_type_returns_415` |
| **Trailing newline regex pitfall (`$`)** | `"sinh_vien_04\n"` khớp `$` trong `re.match` của Python | Dùng `re.fullmatch()` + chặn ký tự điều khiển `[\x00-\x1f\x7f]` trên chuỗi **chưa trim** ở cả Python và JS | `test_all_sample_payloads` (`edge_crlf_trailing_newline`) |
| **Chữ số Unicode (`"٢١"`)** | `"٢١".isdigit()` là `True` trong Python nhưng fail regex JS | Dùng regex ASCII `^[0-9]{1,3}$` ở cả hai phía | `test_age_int_vs_bool_and_bounds`, `test_js_and_python_format_parity_via_node` |
| **Mật khẩu toàn khoảng trắng / NUL / quá dài** | `"        "` (8 dấu cách), `"valid\x00pwd"`, hoặc 10 MB gây DoS PBKDF2 | Không trim mật khẩu (giữ nguyên mật khẩu người dùng); chặn `\x00`, chặn toàn khoảng trắng, giới hạn `8..128` ký tự | `test_password_max_len_and_nul_byte` |
| **Email biên RFC 5321** | `a..b@x.com`, `.a@x.com`, local-part > 64, total > 254 | Kiểm tra `len(email) <= 254`, `len(local_part) <= 64`, chặn `..`, chặn `.` đầu/cuối | `test_email_boundary_edge_cases` |
| **DoS qua header `X-Simulated-WAN-Ms` / payload lớn** | Gửi `999999`, `NaN`, `Infinity`, `-5` hoặc JSON > 16 KB | `MAX_CONTENT_LENGTH = 16 KB` (`413`); parse finite float clamped `0..1000` (`400`) | `test_oversized_payload_returns_413`, `test_wan_header_validation_and_bounds` |
| **XSS / Lộ mật khẩu / Lộ username tồn tại** | Phản ánh input vào `innerHTML`, log password, trả danh sách `TAKEN_USERS` | Chỉ dùng `textContent` trong JS; áp dụng CSP `script-src 'self'`; không bao giờ trả password; `/api/rules` không tiết lộ `TAKEN_USERS` | `test_index_page_and_security_headers`, `test_static_js_cache_policy_and_api_no_store`, `test_all_sample_payloads` |
| **Werkzeug Debugger RCE** | Bật `debug=True` khi triển khai | Mặc định `FLASK_DEBUG=0`; chỉ bật khi dev cục bộ chủ động | Kiểm tra `main.py` |

#### 3.3. Lưu ý bổ sung khi triển khai Production
* **HTTPS/TLS & HSTS:** Mã hóa kênh truyền để bảo vệ mật khẩu và cookie trên đường mạng.
* **TOCTOU / Race condition khi kiểm tra trùng username:** Dùng ràng buộc `UNIQUE` ở cấp cơ sở dữ liệu (PostgreSQL/MySQL) thay vì pattern check-then-insert trên ứng dụng.
* **Chống brute-force & username enumeration:** Bổ sung rate limiting theo IP/account và thông báo tổng quát nếu cần bảo vệ quyền riêng tư.
* **Băm mật khẩu & CSRF:** Nâng lên `Argon2id` hoặc `PBKDF2-HMAC-SHA256 >= 600,000` vòng (theo OWASP), và dùng CSRF token nếu chuyển sang xác thực bằng cookie session.

---

## PHẦN II: KẾT QUẢ THỰC NGHIỆM (PRACTICAL LAB — SLIDE 21)

### 1. Phương pháp đo đạc
* **Mô phỏng WAN RTT thực tế:** Tách đôi header `X-Simulated-WAN-Ms` thành **uplink** (`RTT/2` trước xử lý) và **downlink** (`RTT/2` sau xử lý). Bộ đếm `server_cpu_ms` dùng `time.perf_counter_ns()` đo thuần CPU Server (không tính thời gian chờ mạng).
* **Đo Local JS chính xác:** Do trình duyệt làm tròn `performance.now()` (chống tấn công timing side-channel), hàm `measureLocalValidation()` chạy lặp `1,000` lần `validateClient()` rồi chia trung bình.
* **Đo Localhost 0 ms:** Không gọi `time.sleep()`, đo hoàn toàn độ trễ loopback OS, TCP/HTTP stack và Flask.
* **Đo băng thông JSON thực tế:** Dùng `TextEncoder().encode().length` trên payload gửi đi và nội dung phản hồi nhận về (chưa tính overhead HTTP/TCP/TLS headers — thực tế tiết kiệm còn lớn hơn).

### 2. Bảng số liệu đo thực tế (Google Chrome + Flask trên Windows)

| Kịch bản kiểm thử | Task 1: Server-Only | Task 2: Split Layout | Delta / Ghi chú |
| :--- | :---: | :---: | :--- |
| **WAN 150 ms — 1 lần gửi lỗi định dạng** | `157.90 ms` (`157.69 ms` mạng + `0.2123 ms` CPU) · `64 B` gửi + `1073 B` nhận = **`1137 B`** | **`0.0038 ms`** (`3.8 µs`) · **`0 B`** (0 HTTP request) | Tiết kiệm **`157.90 ms` (`100.00%`)**, nhanh hơn **`41,553×`**, tiết kiệm **`1137 B` JSON** |
| **WAN 150 ms — TB 10 vòng lỗi định dạng** | `157.00 ms` · **`1137 B/lần`** (10 HTTP requests) | **`0.0008 ms`** (`0.8 µs`) · **`0 B/lần`** (0 HTTP requests) | Tiết kiệm **`157.00 ms` (`100.00%`)**, nhanh hơn **`196,250×`** |
| **Localhost 0 ms — TB 10 vòng lỗi định dạng** | `5.47 ms` · **`1135 B/lần`** (10 HTTP requests) | **`0.0010 ms`** (`1.0 µs`) · **`0 B/lần`** (0 HTTP requests) | Tiết kiệm **`5.47 ms` (`99.98%`)**, nhanh hơn **`5,525×`** |
| **Task 2 với `admin` (định dạng đúng, trùng username)** | — | `156.10 ms` (`156.01 ms` mạng + `0.0905 ms` CPU) · `98 B` + `427 B` = `525 B` | `HTTP 400 server_authoritative` — ranh giới bắt buộc ở Server |
| **Task 1 với `sinh_vien_01` (hợp lệ)** | `225.80 ms` (`157.49 ms` mạng + **`68.312 ms` PBKDF2**) · `110 B` + `276 B` = `386 B` | — | `HTTP 200 accepted` — băm mật khẩu 100k vòng trên Server |
| **Bypass Client (`Tamper POST` dữ liệu sai)** | — | `161.50 ms` (`161.40 ms` mạng + `0.0960 ms` CPU) · `64 B` + `1072 B` = `1136 B` | `HTTP 400 server_format` — Server chặn thành công request giả mạo |

*(Ghi chú khoa học: Tốc độ `0.8 µs` ở vòng benchmark 10 lượt nhanh hơn `3.8 µs` ở lượt đầu nhờ tối ưu hóa V8 JIT warm-up trên cùng payload lặp lại; ngoài ra đây chỉ là thời gian CPU kiểm tra biểu thức chính quy, chưa bao gồm vài µs/ms cập nhật bố cục DOM của trình duyệt.)*

### 3. Đối chiếu 8 Giả định sai lầm (Theo đúng thứ tự Lecture 01 — Slide 9)

| # | Giả định sai (Slide 9) | Mức độ giảm thiểu | Phân tích từ kiến trúc Local Validation |
| :---: | :--- | :---: | :--- |
| **1** | **The network is reliable** *(Mạng luôn tin cậy)* | **Giảm phụ thuộc** | Khi mạng chập chờn hoặc mất kết nối tạm thời, Task 2 vẫn báo lỗi định dạng ngay tại trình duyệt thay vì treo chờ timeout như Task 1. |
| **2** | **The network is secure** *(Mạng luôn an toàn)* | **Không giải quyết** | Client validation không chống được attacker gửi request trực tiếp (nút *Bypass Client*). Bắt buộc duy trì `validate_server_format()` trên Server. |
| **3** | **The network is homogeneous** *(Mạng đồng nhất)* | **Giảm tác động** | JavaScript chạy thống nhất theo chuẩn Web/ECMAScript trên mọi thiết bị/trình duyệt client, tách biệt với nền tảng Python trên Server. |
| **4** | **The topology does not change** *(Cấu trúc mạng không đổi)* | **Tăng độc lập** | Dù tuyến mạng, địa chỉ IP hoặc proxy thay đổi, thao tác kiểm tra định dạng cục bộ vẫn chạy ổn định mà không cần gọi qua mạng. |
| **5** | **Latency is zero** *(Độ trễ bằng 0)* | **Giải quyết trực tiếp** | **Trọng tâm của bài Lab:** Phá bỏ giả định độ trễ bằng 0 bằng cách triệt tiêu 1 vòng RTT đồng bộ cho mọi lỗi định dạng, giữ trọn *The Illusion of One*. |
| **6** | **Bandwidth is infinite** *(Băng thông vô hạn)* | **Tiết kiệm 100%** | Ngăn chặn `1137 B` JSON (chưa kể header TCP/HTTP/TLS) mỗi lần người dùng nhập sai định dạng. |
| **7** | **Transport cost is zero** *(Chi phí truyền tải bằng 0)* | **Giảm chi phí Server** | Loại bỏ chi phí mở socket, serialize/parse JSON và giải phóng hoàn toàn chu kỳ CPU Server khỏi dữ liệu rác. |
| **8** | **There is one administrator** *(Chỉ có 1 quản trị viên)* | **Không liên quan** | Thuộc bài toán tin cậy và quản trị đa miền (multi-domain administration), nằm ngoài phạm vi form validation cục bộ. |

> *Ghi chú đối chiếu học thuật:* Bảng trên đánh số theo đúng **Lecture 01 — Slide 9**. Trong thứ tự gốc của L. Peter Deutsch / Sun Microsystems (1994), 8 giả định lần lượt là: (1) reliable, (2) latency is zero, (3) bandwidth is infinite, (4) secure, (5) topology doesn't change, (6) one administrator, (7) transport cost is zero, (8) homogeneous.

---

## PHẦN III: LỜI GIẢI 4 CÂU HỎI ÔN TẬP (CONCEPT REVIEW — SLIDE 20)

### Review Question 1
> **Can you map a real-world scenario to all 7 ISO Transparencies? Where do they inherently conflict?**

**Kịch bản thực tế:** Hệ thống xem video/hội nghị và lưu trữ đám mây toàn cầu (ví dụ **YouTube / Netflix** hoặc **Google Drive**), ánh xạ chính xác theo **7 loại Transparency tại Lecture 01 — Slide 5**:

1. **Access Transparency:** Ẩn sự khác biệt về biểu diễn dữ liệu và phương thức truy cập — client trên Windows, macOS, Android, iOS đều gọi cùng giao diện REST/HTTP/JSON mà không cần quan tâm server dùng Linux, x86/ARM hay hệ lưu trữ nào.
2. **Location Transparency:** Ẩn vị trí vật lý của tài nguyên — URL dạng `https://youtube.com/watch?v=...` không tiết lộ địa chỉ IP hay trung tâm dữ liệu (Singapore, Tokyo, Oregon) đang phục vụ.
3. **Migration Transparency:** Ẩn việc tài nguyên **đã được di chuyển** (ngoại tuyến) sang máy chủ mới — quản trị viên chuyển cơ sở dữ liệu video/tài liệu sang cluster khác lúc bảo trì mà người dùng vẫn dùng nguyên URL cũ.
4. **Relocation Transparency:** Ẩn việc tài nguyên/đầu cuối **đang di chuyển trong lúc vẫn hoạt động** — laptop/điện thoại xem video di chuyển giữa các trạm Wi-Fi/4G/5G (roaming) hoặc máy ảo live-migrate giữa hai host mà kết nối không bị đứt.
5. **Replication Transparency:** Ẩn sự tồn tại của nhiều bản sao — video phổ biến được nhân bản tại nhiều máy chủ CDN toàn cầu nhưng người dùng chỉ thấy một tên/URL logic duy nhất.
6. **Concurrency Transparency:** Ẩn việc chia sẻ đồng thời mang tính cạnh tranh — hàng triệu người dùng cùng xem, thích, bình luận hoặc sửa tài liệu nhờ cơ chế khóa/giao dịch mà không làm hỏng dữ liệu.
7. **Failure Transparency:** Ẩn sự cố và quá trình khôi phục — khi một node CDN gặp sự cố, bộ cân bằng tải tự động định tuyến sang bản sao dự phòng (trong góc nhìn người dùng chỉ thấy chậm tạm thời).

**Các xung đột nội tại (*inherent conflicts*):**
* **Replication vs. Concurrency / Consistency:** Nhân bản dữ liệu rộng khắp giúp tăng tốc đọc và chịu lỗi, nhưng khi có ghi đồng thời thì việc đồng bộ nhất quán chặt (strong consistency) buộc phải đồng thuận/khóa phân tán qua WAN — làm tăng độ trễ (liên hệ định lý CAP và giới hạn tốc độ ánh sáng ở Slide 6).
* **Failure Transparency vs. Performance (Slide 6):** Che giấu triệt để lỗi bằng cách retry vô hạn làm chậm cả hệ thống; trong nhiều trường hợp nên lộ lỗi (*expose failure*) hoặc fail-fast.
* **Location Transparency vs. Context-Awareness (Slide 6):** Trong hệ thống phổ cập (*ubiquitous computing*), đôi khi cần **phơi bày** vị trí vật lý (ví dụ in ra máy in ở gần phòng mình thay vì máy in mặc định cách xa).

---

### Review Question 2
> **What are the 4 fundamental rules of decentralized algorithms? Why does a central clock violate them?**

**4 quy tắc cơ bản (Lecture 01 — Slide 8):**
1. **Không có máy nào nắm giữ trạng thái hoàn chỉnh** của toàn hệ thống (*No machine has complete state*).
2. **Mọi quyết định chỉ dựa trên thông tin cục bộ** (*Decisions use local info*).
3. **Sự cố của một máy không làm sụp đổ thuật toán** (*Failure of one doesn't ruin the algorithm*).
4. **Không giả định ngầm về sự tồn tại của một đồng hồ toàn cục** (*No implicit global clock*).

**Lý do đồng hồ trung tâm (*central clock*) vi phạm:**
* **Vi phạm trực tiếp Quy tắc 4:** Áp đặt một thời gian toàn cục duy nhất, điều bất khả thi về mặt chính xác tuyệt đối do độ trễ mạng biến thiên (*jitter*) và bất định khi truyền tin qua WAN.
* **Vi phạm Quy tắc 3:** Máy giữ đồng hồ trung tâm trở thành **điểm lỗi đơn lẻ (*Single Point of Failure — SPOF*)**; khi nó sập hoặc mất mạng, toàn bộ thuật toán phụ thuộc vào thứ tự thời gian của nó tê liệt.
* **Vi phạm mục tiêu mở rộng (*Scalability*):** Tập trung mọi truy vấn đồng bộ thời gian về một nút duy nhất tạo ra nút thắt cổ chai (*centralization bottleneck*, Slide 8).

---

### Review Question 3
> **How does the separation of Policy and Mechanism directly support the goal of Openness?**

Theo **Lecture 01 — Slide 7**:
* **Mechanism (*The How*):** Cơ chế nền tảng do hệ thống cung cấp thông qua các giao diện chuẩn/trung lập (ví dụ trình duyệt cung cấp cơ chế cache/lưu trữ, tải và xóa; HTTP server cung cấp cơ chế vận chuyển JSON).
* **Policy (*The What*):** Quy tắc cụ thể do ứng dụng hoặc người dùng cấu hình (lưu file nào, trong bao lâu, khi nào xóa cache; hoặc trong bài Lab này là bộ quy tắc regex/độ dài/min-max tuổi trả về tại `GET /api/rules`).

**Cách tách biệt hỗ trợ mục tiêu Openness (Tính mở):**
1. **Khả năng mở rộng & thay thế linh hoạt (*Extensibility*):** Các thành phần không bị đóng cứng (*monolithic*). Ta có thể thay đổi chính sách kiểm tra (ví dụ đổi tuổi tối thiểu từ 13 sang 18, hoặc đổi giải thuật đuổi cache từ LRU sang LFU) mà không phải viết lại lõi cơ chế giao tiếp HTTP.
2. **Tính tương tác & khả chuyển (*Interoperability & Portability*):** Giao diện trung lập (chuẩn HTTP, JSON, ECMAScript) cho phép nhiều client/service khác nhau do các bên khác nhau xây dựng đều có thể cắm (*plug-in*) các chính sách riêng của mình vào cùng một hệ thống mở.

---

### Review Question 4
> **In an autonomic feedback loop, how does Astrolabe's hierarchical aggregation feed the Analyze phase?**

Theo **Lecture 01 — Slides 17 & 18**, vòng lặp tự quản trị gồm 3 pha chính:
$$\text{Monitor (Giám sát)} \longrightarrow \text{Analyze (Phân tích)} \longrightarrow \text{Act (Hành động)}$$
*(tương ứng pha `Act` bao hàm `Plan` + `Execute` trong mô hình MAPE-K mở rộng).*

* **Vấn đề ở pha Monitor khi quy mô lớn:** Nếu hàng chục nghìn node đồng loạt gửi số liệu thô về một máy phân tích trung tâm sẽ gây nghẽn băng thông và tạo nút thắt cổ chai.
* **Cơ chế tổng hợp phân cấp của Astrolabe (Slide 18):**
  * **Monitor:** Thu thập trạng thái liên tục trên hàng nghìn node bằng giao thức trao đổi dạng tin đồn (**gossip-based exchange**), không cần máy chủ trung tâm.
  * **Tổng hợp phân cấp (*Hierarchical Aggregation*):** Các node được tổ chức thành cây các vùng (**zones**). Ở mỗi tầng vùng, Astrolabe dùng các **truy vấn giống SQL (*SQL-like queries*)** để tính toán các đại lượng tóm tắt (`AVG`, `COUNT`, `MIN`, `MAX`, …) từ các zone con.
* **Cách nuôi pha Analyze và Act:**
  * Thay vì ngập lụt trong log thô từng máy, pha **Analyze** nhận ngay các bản tóm tắt trạng thái toàn cục nhỏ gọn theo thời gian thực (ví dụ tải trung bình, số node lỗi của từng cụm/khu vực) để đối chiếu với ngưỡng chính sách (*policy limits*).
  * Nhờ chi phí băng thông thấp và độ trễ nhỏ, kết quả tổng hợp được cung cấp động cho các ứng dụng tầng trên ở pha **Act** nhằm kích hoạt cảnh báo hoặc tái phân bổ tài nguyên tự động.

---

## PHẦN IV: KẾT LUẬN

1. Thực nghiệm chứng minh việc chuyển logic kiểm tra định dạng về Client (`static/app.js`, cache một lần) triệt tiêu hoàn toàn **1 vòng RTT đồng bộ** và **`1137 B` JSON** cho mỗi lần nhập sai — đạt phản hồi dưới `0.01 ms` ở tầng kiểm tra JS (so với `157.00 ms` ở WAN 150 ms và `5.47 ms` ở localhost thuần).
2. Mô hình **Smart Client, Defensive Server** kết hợp hài hòa hai yêu cầu cốt lõi của hệ thống phân tán: **giấu độ trễ mạng WAN** (*Latency Hiding*) để giữ *The Illusion of One* và **tái xác thực nghiêm ngặt ở Server** để bảo đảm toàn vẹn, an toàn dữ liệu.
