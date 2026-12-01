# Partner Platform — các điểm BE/FE làm khác PRD v1.8 (có chủ đích)

**Mục đích:** ghi lại những chỗ hệ thống hiện tại khác `partner-platform-prd-v1.8.md` **đã được team / dev / PO xác nhận là chủ đích**, để:
- update PRD (việc của M6);
- QA không log nhầm thành bug, và sửa expected của test case cho đúng.

Chỗ nào khác PRD mà **chưa ai xác nhận** thì không ghi ở đây — đó vẫn là bug hoặc câu hỏi mở (xem `PARTNER_TODO_S4-S6_vi.md` mục 8).

**Cách cập nhật:** mỗi thay đổi mới đã được xác nhận (PO / dev / team) → thêm 1 dòng `D<n>` ở bảng dưới (ai xác nhận + ngày + ảnh hưởng tới TC / bug) và 1 dòng ở bảng "Việc update PRD".

---

## Danh sách thay đổi

| # | Mục PRD | PRD ghi | Thực tế (BE/FE) | Xác nhận | Ảnh hưởng test / bug |
|---|---|---|---|---|---|
| D1 | §12.1 B3, §5.1 — duyệt partner | Quy trình **cố định 3 bước, theo thứ tự**: SA Review (phải có hợp đồng đã ký) → Legal Countersign → SA Final Approval; UI là FSM 3 bước, không phải 1 nút Approve | **Approval chain "N người duyệt"** cấu hình được: SA add người duyệt theo vai trò (vd SA, Finance, Director); tất cả duyệt xong → partner Active. Người tạo không tự duyệt được | Team, 03/11/2026 (theo feedback của Aashwij: approval chain cấu hình được) | 5.1a tính Done. UI_SA_PARTNER_MODULE_004/005/006 (viết theo FSM 3 bước, chưa automate) phải viết lại theo approval chain |
| D2 | Toàn PRD (§2.1, §4.3, §4.4, §4.7…) — đơn vị tiền | Mọi số tiền (ACV, commission, ARR) viết bằng **USD** | Số tiền theo **đơn vị chuẩn của plan**: plan quyết định tiền tệ (field `currency`), không chỉ USD. Từ 20/10/2026: đăng ký deal có `planId` mà gửi kèm `currency` / `billingCycle` → 400; currency chỉ còn ở custom plan | Dev, trước 03/11/2026 | Test UI: số tiền hiển thị theo currency của plan, không quy về USD. Field `actualAcvCents` là của BE, chỉ test API kiểm. Kết quả: BUG-UI-030 không phải bug (test UI kiểm field BE); BUG-API-055 / 056 không phải bug (expected cũ đòi quy đổi sang USD) → sửa expected bước 5–6 của E2E |
| D3 | Risk R7 + §4.4 Step 1–2 — dữ liệu prospect khi đăng ký deal | R7: chỉ thu **domain + name + email**. §4.4: Step 1 có Country; Step 2 có Title (optional); logo / headcount tự điền (auto-enrich) từ domain | Wizard bước 1 có thêm: **Country** (để biết khách thuộc nước nào → có thể giảm giá trong plan), **Title** + **Headcount** (không bắt buộc), **Logo** (tạm bỏ qua — team đang xem file store để upload logo / document), **Phone** (không bắt buộc) | Team, trước 03/11/2026 | Không phải bug — BUG-UI-032 đã CLOSE. UI_SECURITY_COMPLIANCE_003 đã kiểm theo danh sách này từ 27/10 (bắt buộc: Company name, Domain, Country, Full name, Email; còn lại optional) |
| D4 | §2.3, §4.4 Step 3 — loại deal | Mỗi lần đăng ký deal, partner tự chọn 1 trong 3 loại: Referral / Reseller / Co-sell | Partner **đã được phân loại từ lúc onboard**, nên deal họ đăng ký **tự động thuộc đúng loại đó**, không phải chọn lại. Giống ngoài thực tế: đại lý ký hợp đồng bán hàng với công ty là đã xếp loại rồi, mọi đơn họ mang về đều theo loại đó. Ví dụ: Duncan PLC là partner Channel → mọi deal đều là Reseller; partner Referral → mọi deal đều là Referral. PRD không sai, chỉ chưa ghi rõ điểm này; design đã làm đúng | Team, 03/11/2026 | Test wizard: loại deal hiển thị phải khớp loại của partner (bảng rule ở `utils/partner_rules.py`) |
| D5 | File requirement 13.1 (không phải PRD) — chọn plan | Sau khi deal **Won** → tạo tenant → partner nhập thông tin công ty → chọn 1 Published Plan, gửi SA duyệt | Partner chọn plan **ngay ở bước Plan của wizard đăng ký deal**, 2 lựa chọn: **plan có sẵn** do SA tạo (chỉ plan published thuộc Starter / Pro / Enterprise) hoặc **Custom** (tuỳ chỉnh — 13.2 / 13.3). Phần "SA review" của requirement chính là bước **SA duyệt deal**: SA kiểm deal (kèm plan đã chọn), làm việc riêng với partner, rồi **approve hoặc reject** deal | Team, 04/11/2026 (có chủ đích) | 13.1 tính Done; TC: UI_MY_PIPELINE_046, API_PARTNER_PORTAL_014. Sửa câu chữ 13.1 trong file requirement |
| D6 | §2.3, §3 Scenario C, §4.5 (BlazeUp REP), §5.2 (Assign BlazeUp rep / Approve + Assign) — deal Co-sell | Deal Co-sell: SA **gán 1 BlazeUp rep** khi duyệt ("Approve + Assign"); rep làm cùng partner, hiện trên Deal Detail; commission **chia 70/30** partner / BlazeUp | **Dừng phần gán người BlazeUp vào deal để chia doanh thu** (gán rep + split 70/30). **Type Co-sell và flow Co-sell vẫn giữ** (đăng ký, SA duyệt, protection…) | PO (Renil), qua dev — QA lead ghi nhận 05/11/2026 | BUG-UI-029 (SA không gán được rep) CLOSE 05/11. UI_SA_PARTNER_MODULE_008 bỏ bước gán rep (còn 3 bước, PASS 05/11). BUG-UI-020 (portal không hiện rep) cùng nguồn — đã CLOSE 27/11/2026, UI_MY_PIPELINE_030 đã bỏ |
| D7 | File requirement 13.4 (không phải PRD) — số plan active mỗi edition | Starter / Pro / Enterprise: **chỉ 1 plan active mỗi edition** tại một thời điểm; Custom được nhiều plan | Plan có trường **Country** (SA hiện cột Country; plan không gắn nước là Global). Mỗi edition chuẩn được có **1 plan published cho mỗi quốc gia**, vì mỗi nước có luật lệ riêng nên plan được publish theo quốc gia. Staging 26/11/2026 có 3 plan Starter published: VN, Antarctica (AQ), Global | QA (người phụ trách test Partner), 26/11/2026 | API_PLAN_CATALOG_001 đổi sang đếm theo (edition, country), không log bug; PASS 26/11/2026. Cố ý kiểm nhẹ: module plan không thuộc phạm vi QA Partner, không test publish plan thứ 2 và nửa Custom |
| D8 | §2.3, §4.4 Step 3 — loại deal (cập nhật lại D4) | D4 (team, 03/11/2026): deal **tự động** thuộc loại của partner, partner không chọn lại (partner Channel → luôn Reseller) | Wizard đăng ký deal, bước 2 "Deal info", có ô **Deal type** cho chọn **Referral / Reseller**, mặc định Referral. Quan sát trên partner Channel ngày 26/11/2026; PASS lần cuối theo D4 là 03/11/2026 | Dev (cố ý) — user (QA) xác nhận 27/11/2026 | Không phải bug. MY_PIPELINE_008, 009, 011, 023 (viết theo D4) FAIL 26–27/11 → phải viết lại theo D8. Chưa rõ: partner Referral có thấy ô chọn này không, và loại nào là mặc định cho từng loại partner — hỏi dev trước khi sửa `utils/partner_rules.py` |

---

## Quy tắc test đi kèm (team, 03/11/2026)

- **Test BE không phụ thuộc FE, test FE không phụ thuộc BE.**
  - Test UI chỉ so các giá trị **hiển thị trên UI** với nhau. Ví dụ: tạo deal → số tiền ở bước plan / summary của wizard phải khớp số tiền hiển thị ở bảng tương ứng; khác là FAIL.
  - Test UI không assert field nội bộ của BE (vd `actualAcvCents`).
- **Giá trị tổng trên dashboard:** phải biết nó cộng từ đâu; tính lại tổng bằng cách gọi API lấy từng giá trị thành phần (nhanh hơn đọc từng dòng trên bảng UI), rồi so với số hiển thị.

---

## Việc update PRD (M6)

| # | Mục PRD cần sửa |
|---|---|
| D1 | §12.1 B3, §5.1 (mockup Partner Application Review còn 3 nút + ghi chú OQ-10 cũ) |
| D2 | Ghi rõ đơn vị tiền theo currency của plan ở §2.1, §4.3, §4.4, §4.7, §5.3, §8.2 |
| D3 | Risk R7 và §4.4 Step 1–2 (danh sách field + lý do Country) |
| D4 | §2.3, §4.4 Step 3: bỏ ô chọn loại deal, ghi rõ loại deal lấy theo loại partner |
| D5 | File requirement (partner_requirement.xlsx) dòng 13.1: chọn plan ở bước Plan của wizard (plan có sẵn / Custom), không phải sau khi Won |
| D6 | §2.3 (dòng Co-sell), §3 Scenario C (gán rep + 70/30), §4.5 mục BlazeUp REP, §5.2 mockup "Assign BlazeUp rep" / "Approve + Assign": ghi rõ phần gán rep + chia doanh thu đã dừng, Co-sell vẫn giữ |
| D7 | File requirement (partner_requirement.xlsx) dòng 13.4: "1 plan active mỗi edition" → "1 plan published mỗi edition cho mỗi quốc gia (plan không gắn nước = Global)" |
| D8 | §2.3, §4.4 Step 3: ghi lại theo D8 — partner chọn loại deal (Referral / Reseller) ở bước Deal info, thay cho D4 "loại deal lấy theo loại partner" |
