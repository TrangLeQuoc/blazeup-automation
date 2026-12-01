# 5.4 Territory Management — TC làm thêm (backlog)

Probe stgsa 03/11/2026 bằng tài khoản SA (chỉ mở form, không tạo / xoá dữ liệu). Nguồn: PRD v1.8 §5.4 (dòng 610–627), §5.1 (dòng 482), data model `partner_territories` (dòng 906), §12 audit (dòng 1080); OpenAPI `sa-partners-api`.

---

## 1. Territory là gì

Vùng thị trường SA giao cho partner: **Region** (danh sách quốc gia) + **Vertical** (ngành / phân khúc) + **Exclusivity**:

| Loại | Ý nghĩa (PRD §5.4) |
|---|---|
| Exclusive | Chỉ partner này được đăng ký deal trong vùng + ngành đó; conflict tự route về partner này |
| Preferred | Nhiều partner cùng làm; conflict → ai đăng ký trước thắng |
| None (UI / API gọi là **Open**) | Thị trường mở, không bảo vệ theo vùng |

Mục đích: chia thị trường giữa các partner, có rule xử khi 2 partner đăng ký cùng khách.

---

## 2. Hiện trạng (probe 03/11/2026)

**SA `/partners/territory`**
- 4 thẻ: Total Territories · Exclusive · Preferred · Countries Covered (đang 0).
- 3 filter: Partner (chỉ liệt kê partner active) · Country · Exclusivity (Exclusive / Preferred / Open).
- Bảng 6 cột: Partner · Label · Countries · Verticals · Exclusivity · Date Range. Đang trống ("No Data Found").
- Nút **New Territory** → drawer "Assign Territory".

**Form "Assign Territory"**
- Partner\* · Label\* · Countries · Verticals (optional — nhập tự do, gợi ý: hr, payroll, benefits, time_tracking, recruiting, expense, compliance) · Exclusivity Type (mặc định Open) · Start Date · End Date · Notes.

**Chi tiết partner `/partners/<id>`**: có mục "Territory Assignments" (gọi `GET /sa/territories?partnerId=…`).

**API (OpenAPI)**

| API | Làm gì |
|---|---|
| `POST /sa-partners-api/v1/sa/territories` | Giao territory. Bắt buộc `partnerId`, `label`, `countries`; thêm `verticals`, `exclusivityType` (exclusive / preferred / open), `exclusivityStartDate`, `exclusivityEndDate`, `notes` (≤ 200 ký tự) |
| `GET /sa/territories` | List, lọc `partnerId` / `country` (ISO alpha-2) / `exclusivityType` |
| `GET /sa/territories/{id}` | Xem 1 territory |
| `DELETE /sa/territories/{id}` | Xoá territory |
| `GET /partner/portal/territories` | Partner xem territory của mình |

- **Không có API sửa** (PUT / PATCH) → muốn đổi phải xoá rồi tạo lại.
- Spec **không nhắc territory** trong luồng đăng ký deal / conflict.

**Chỗ lệch nhỏ (chưa xác nhận là chủ đích)**
- Form không đánh dấu Countries bắt buộc, nhưng API bắt buộc `countries`.
- PRD gọi "None", UI / API gọi "Open".
- PRD không có field Label.

---

## 3. TC đã có (không làm lại)

| TC | Nội dung | Trạng thái (23/10) |
|---|---|---|
| API_TERRITORIES_001 | Giao territory (POST) | ✅ PASSED — *cột mô tả trên test plan ghi sai "SA lists portal users…", cần sửa trên Google Sheet* |
| API_TERRITORIES_002 / 003 / 004 | List / get by id / xoá | ✅ PASSED |
| API_TERRITORIES_011 / 013 / 014 / 015 | Negative của 001 / 002 / 003 / 004 | ✅ PASSED |
| API_TERRITORIES_012 | Partner thứ 2 không lấy được quốc gia đã Exclusive (lúc giao) | ✅ PASSED |
| API_PARTNER_PORTAL_005 | Partner xem territory của mình | ✅ PASSED |
| UI_SA_PARTNER_MODULE_012 | Trang load, form rỗng bị chặn, giao Exclusive có ngày, hiện trên chi tiết partner, xoá | Session "Ui automation" build 03/11 — phủ U1, U2, U6, U7 và phần "form rỗng" của U3 |

---

## 4. TC làm thêm — đã build + chạy 04/11/2026

Nguyên tắc chung: partner tạm (soft-delete sau khi chạy), territory tạo ra đều bị xoá; quốc gia lấy trong nhóm hiếm dùng (MT, LU, LI, MC, SM, AD …) và chỉ lấy quốc gia **chưa ai giữ Exclusive** lúc chạy, để không đụng data khác.

### UI (SA) — `tests/blazeup/ui/partner_sa/test_sa_territory_rules.py`

| # | TC | Kiểm gì | Kết quả 04/11 |
|---|---|---|---|
| U1, U2, U6, U7 | UI_SA_PARTNER_MODULE_012 | (đã có — xem mục 3) | — |
| U3 | **UI_SA_PARTNER_MODULE_025** (12060525) | **BUG-UI-050** · End Date trước Start Date → bị từ chối, không lưu | ❌ FAIL — lịch không khoá ngày trước Start, form gửi start 2026-12-15 / end 2026-11-05 và BE trả 201 |
| U4 | **UI_SA_PARTNER_MODULE_026** (12060526) | Partner B gán Exclusive quốc gia A đang giữ → 400, toast conflict, hộp thoại vẫn mở, không lưu | ✅ PASS |
| U5 | **UI_SA_PARTNER_MODULE_027** (12060527) | Filter Exclusivity / Partner / Country → gửi đúng tham số, chỉ còn dòng khớp | ✅ PASS |
| U8 | **UI_SA_PARTNER_MODULE_028** (12060528) | **BUG-UI-051** · Audit Log (Partner) có dòng assigned + removed, ghi tên SA | ❌ FAIL — có đủ 2 dòng nhưng actor là **"Unknown user 6aa3…5283"** |

### API — `tests/blazeup/api/partner/test_sa_territories.py`

| # | TC | Kiểm gì | Kết quả 04/11 |
|---|---|---|---|
| A1 | **API_TERRITORIES_005** (2060405) | **BUG-API-061** · POST cùng territory 2 lần → 409 hoặc trả bản đầu | ❌ FAIL — lần 2 vẫn 201, tạo **2 bản ghi trùng** |
| A2 | **API_TERRITORIES_006** (2060406) | 2 partner cùng giữ Preferred 1 quốc gia | ✅ PASS |
| A3 | **API_TERRITORIES_007** (2060407) | **BUG-API-062** · Exclusive theo cặp quốc gia + vertical: cùng vertical → 400, khác vertical → 201 | ❌ FAIL — khác vertical vẫn 400: BE tính Exclusive **theo quốc gia, bỏ qua vertical** |
| A4 | **API_TERRITORIES_008** (2060408) | **BUG-API-063** · Exclusive đã hết hạn (2025) không còn chặn quốc gia | ❌ FAIL — vẫn 400 conflict: BE **không xét ngày kết thúc** |
| A5 | **API_TERRITORIES_009** (2060409) | Portal chỉ trả territory của chính partner | ✅ PASS |
| A6 | **API_TERRITORIES_010** (2060410) | Audit log có `partner.territory.assigned` / `.removed`, đúng resource + actor | ✅ PASS (mỗi hành động bị ghi **2 dòng** — chỉ quan sát, không assert) |
| A7 | **API_TERRITORIES_016** (2060416) | **BUG-API-064** · Partner khác đăng ký deal ở quốc gia đang có Exclusive → bị chặn / báo conflict | ❌ FAIL — 201, `conflictStatus` none: **rule territory chưa áp vào deal** |
| (thêm) | **API_TERRITORIES_017** (2060417) | **BUG-API-065** · API: End Date trước Start Date → 400 | ❌ FAIL — 201 (bản API của U3) |

**Tổng:** 4 UI + 8 API mới → 5 PASS, 7 FAIL. Các FAIL đều là chỗ sản phẩm lệch PRD / thiếu validation (message "confirm with BE"), đã log bug 04/11 (BUG-API-061 → 065, BUG-UI-050 → 051).

---

## 5. Câu hỏi cho Khoa / Toby (trả lời sẽ quyết định FAIL nào là bug)

| # | Câu hỏi | Ai | TC |
|---|---|---|---|
| 1 | Rule Exclusive / Preferred có áp vào đăng ký deal + conflict không (PRD §5.4)? Hiện chưa áp | Khoa | API_TERRITORIES_016 |
| 2 | Exclusive tính theo quốc gia hay theo cặp quốc gia + vertical? Hiện theo quốc gia | Khoa | API_TERRITORIES_007 |
| 3 | Exclusive hết hạn có giải phóng quốc gia không? Hiện không | Khoa | API_TERRITORIES_008 |
| 4 | POST trùng tạo 2 bản ghi, và End trước Start vẫn lưu — có chặn không? | Khoa (+ Toby cho lịch) | API_TERRITORIES_005 / 017, UI_025 |
| 5 | Audit Log hiện actor "Unknown user" cho sự kiện territory; mỗi hành động ghi 2 dòng — chủ đích? | Toby / Khoa | UI_028, API_010 |
| 6 | Không có API / nút sửa territory là chủ đích? | Toby / Khoa | — |
