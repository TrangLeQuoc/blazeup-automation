# Partner module — đánh giá feature theo test case + plan Milestone M4 → M6

**Lịch:** M4 / S4 02/11 → 15/11 · M5 / S5 16/11 → 29/11 · M6 / S6 30/11 → 06/12 (1 tuần, chỉ review/regression/UAT, không nhận việc mới).
**Quy ước (Dave):** milestone = sprint 2 tuần; mọi task phát sinh (bug, issue, change request) gắn vào milestone của sprint đang làm.

**Nguồn (ngày):**
- Danh sách feature + map feature → test case: `partner_requirement.xlsx`, cột *Test Case IDs* (file cập nhật lần cuối 25/09).
- Status test case: lần chạy automation gần nhất sau 23/10 (phần lớn 26–27/10, thư mục `results/`); TC chưa chạy lại thì lấy theo `Partner_Platform_Test_Plan.xlsx` (23/10).
- Bug: `Bug_Tracker.xlsx` (27/10).

## Cách đọc status test case

| Ký hiệu | Status TC | Ý nghĩa với feature |
|---|---|---|
| ✅ | PASSED | Feature **có** và đúng ở phần TC kiểm |
| ❌ | FAILED | Feature **có nhưng sai / thiếu** so với PRD |
| ⛔ | BLOCKED | **Chưa kiểm được** — thường do màn chưa deploy, chưa có data, hoặc phụ thuộc feature khác |
| ⬜ | NOT_STARTED | TC chưa viết / chưa chạy |

**Kết luận cho từng feature:**
- ✅ **Đã có** — các TC trực tiếp đều PASS → chuyển sang Done.
- ❌ **Có nhưng sai/thiếu** — có ít nhất 1 TC trực tiếp FAIL.
- 🟡 **Có một phần** — có TC PASS, phần còn lại BLOCKED (chưa kiểm được).
- ⛔ **Chưa có** — TC trực tiếp đều BLOCKED.
- ➖ **Chưa có TC** — không đánh giá được bằng test case.

> Cột *Test Case IDs* trong file requirement map khá rộng (vd 5.2a được gán cả TC đăng ký/duyệt deal). Bảng dưới chỉ tính **TC test trực tiếp feature đó**; TC lệch sang feature khác được chuyển về đúng feature (mục 3, 4).

---

## Milestones trên tool (project INTL-7)

| Milestone | Sprint | Thời gian | Trạng thái (27/10) |
|---|---|---|---|
| M1 · Sprint 1 — Dashboard & My Clients (build) | S1 | 21/09 → 04/10 | Đã qua |
| M2 · Sprint 2 — Dashboard & My Clients (finish) + Referral flow | S2 | 05/10 → 18/10 | Đã qua |
| M3 · Sprint 3 — Reseller E2E + Referral start | S3 | 19/10 → 01/11 | Đang chạy |
| **M4 · Sprint 4 — Flow blockers + core features** | S4 | 02/11 → 15/11 | Mục 5 |
| **M5 · Sprint 5 — Commission, Plan & Catalog + stretch** | S5 | 16/11 → 29/11 | Mục 6 |
| **M6 · Sprint 6 — Review, regression & UAT (release)** | S6 | 30/11 → 06/12 | Mục 9 |

M3: bỏ câu "Build CRM bridge (10.2)" khỏi description — 10.2 chưa ai làm, đã chuyển sang M4.

**Description dán vào tool:**

- **M4:** Sprint 4 (02/11–15/11). Fix flow blockers: commission chain (BUG-API-057/059), Mark as Won, SA Audit Log. Fix wrong features: 1.3, 3-C, 4.3, 4.6, 5.2a + My Pipeline, domain-conflict warning. Finish partial: 2.4, 4.2, 5.4, 6.2, 7.2, 8.6. Build: 2.1a, 3-H, CRM bridge 10.2, 4.12, 13.1, 13.4. Target: 52/79 requirement items (66%). Also includes bugs, issues and CRs raised this sprint.
- **M5:** Sprint 5 (16/11–29/11). Core: commissions + SA ledger (4.7, 5.6, 10.9), OQ-18, custom/change plan (13.2–13.11), umbrella 10.6, 10.8; remaining bugs (deal notes/docs/rep, conflict confirmation, mobile, currency, Team/Users/Auth API). Stretch: Expansion, MSP, Training & Resources (+10.7), Blazey, data residency. Target: 66/79 (84%) core, 79/79 with stretch. Also includes bugs, issues and CRs raised this sprint.
- **M6:** Sprint 6 (30/11–06/12, 1 week). Review sprint — no new scope. P1 regression + Reseller and Referral E2E on staging, UAT/demo with PO, sign off the referral + reseller flow. Update PRD (approval chain, plan/catalog) and the requirement file. Buffer only for Sprint 4–5 spill-over; anything still open is reported to the lead at sprint start.

---

## 1. Tổng kết

- File requirement: 86 mục, 79 trong scope (bỏ 7 mục Rejected: 1.2, 3-E, 8.4, 10.3, OQ-14, OQ-15, OQ-17). File ghi xong **30/79**; **49 mục** file ghi chưa xong.
- Đánh giá lại 49 mục đó bằng test case:

| Kết luận | Số mục | Mục |
|---|---:|---|
| ✅ Đã có (chuyển Done) | 5 | 2.2a, 3-B, 5.5, 13.8 *(13.8 theo quan sát staging, không có TC)*, 5.1a *(quyết định 03/11)* |
| ❌ Có nhưng sai/thiếu | 5 | 1.3, 3-C, 4.3, 4.6, 5.2a |
| 🟡 Có một phần | 7 | 2.4, 4.2, 4.7, 5.4, 6.2, 7.2, 8.6 |
| ⛔ Chưa có | 15 | 2.1a, 3-F, 3-G, 3-H, 4.8, 4.9, 4.9a, 5.6, 7.3, 7.4, 9.2, 9.3, 10.2, 10.10, OQ-18 |
| ➖ Chưa có TC | 17 | 4.11, 4.12, OQ-8, 10.6, 10.7, 10.8, 10.9, 13.1, 13.2, 13.3, 13.4, 13.5, 13.6, 13.7, 13.9, 13.10, 13.11 |

- Sau khi chuyển 5 mục ✅: **đã xong 35/79 = 44%**, plan còn **44 mục**.
- Ngoài ra **6 nhóm feature file ghi Done nhưng TC đang FAIL** (mục 3) — phải fix, nếu không sẽ tính sai %.

**% hoàn thành dự kiến theo milestone** (đếm theo số mục requirement, giả định mục trong milestone làm xong hết):

| Mốc | Thêm | Xong cộng dồn | % |
|---|---:|---:|---:|
| Hiện tại (03/11) | — | 35/79 | 44% |
| Hết M4 (15/11) | +17 | 52/79 | **66%** |
| Hết M5 — core (29/11) | +14 | 66/79 | **84%** |
| Hết M5 — cả stretch | +13 | 79/79 | 100% |

> % trên chỉ đúng khi các feature ở mục 3 (file ghi Done nhưng TC đang FAIL) cũng được fix — chúng đang được tính vào 34 mục đã xong.

---

## 2. Bảng chi tiết 49 feature file ghi "chưa xong"

| ID | Feature | File (FE / BE) | Test case trực tiếp (status) | Kết luận | Còn thiếu / sai | Milestone |
|---|---|---|---|---|---|---|
| 1.3 | Native Client Health Data | NS / NS | UI_MY_CLIENTS_008 ✅ · UI_MY_CLIENTS_003 ❌ · API_CLIENT_HEALTH_MSP_002 ⛔ · UI_MY_CLIENTS_010 ⛔ | ❌ | Filter Health = At risk chạy, nhưng không có data usage ("Usage isn't available yet", BUG-UI-025); API health metrics chưa có; Blazey insight chưa có | M4 |
| 2.1a | PSM Allocation ($1.5M Premier) | NS / NS | API_ACCOUNT_MANAGEMENT_009 ⛔ | ⛔ | Chưa có PSM dedicated/shared | M4 |
| 2.2a | Reseller Pricing Authority | NS / Done | API_ACCOUNT_MANAGEMENT_006 ✅ · UI_MY_PIPELINE_008 ✅ · UI_MY_PIPELINE_009 ✅ · UI_MY_PIPELINE_023 ✅ | ✅ | — (deal reseller không lưu giá bán cho khách, đúng PRD) | Done |
| 2.4 | Certification Programme | NS / Done | API_CERTIFICATIONS_SA_002/003/004 ✅ · API_ACCOUNT_MANAGEMENT_010 ✅ · API_CERTIFICATIONS_SA_001 ⬜ · UI_TRAINING_001/002 ⛔ | 🟡 | BE có (revoke, list, expiring, event); FE chưa có (trang Training chưa deploy); TC SA grant cert (001) chưa viết | M4 |
| 3-B | Scenario B: Reseller-Led | NS / Done | API_DEAL_REGISTRATION_PIPELINE_002 ✅ · UI_MY_PIPELINE_009 ✅ | ✅ | Feature có; E2E Reseller còn bug ACV/commission (mục 3) | Done |
| 3-C | Scenario C: Co-sell | In Progress / Done | API_DEAL_REGISTRATION_PIPELINE_003 ✅ · UI_SA_PARTNER_MODULE_008 ❌ · API_DEAL_REGISTRATION_PIPELINE_011/012 ⛔ · API_TENANT_PROVISIONING_ATTRIBUTION_001/010 ⛔ · UI_MY_PIPELINE_010/016/017/018 ⛔ | ❌ | Đăng ký co-sell qua API được; wizard không cho chọn co-sell; Gán người BlazeUp vào deal để chia doanh thu (rep / split 70/30) dừng theo PO (Renil) — BUG-UI-029 CLOSE 05/11; type Co-sell và flow vẫn giữ | M4 |
| 3-F | Scenario F: Expansion | NS / NS | API_COMMISSIONS_PAYOUTS_001 ⛔ · API_TENANT_PROVISIONING_ATTRIBUTION_004/005/006 ⛔ · UI_MY_CLIENTS_004 ⛔ | ⛔ | Chưa có (chi tiết client không có nút expansion) | M5 stretch |
| 3-G | Scenario G: MSP Model | NS / N/A | API_AUTH_ACCESS_CONTROL_005 ⛔ · API_CLIENT_HEALTH_MSP_003/004/006/007/009 ⛔ · API_TENANT_PROVISIONING_ATTRIBUTION_009 ⛔ · UI_MY_CLIENTS_005/006 ⛔ | ⛔ | Chưa có | M5 stretch |
| 3-H | Tech Partner Also Resells | NS / N/A | API_COMMISSIONS_PAYOUTS_015 ⛔ · UI_PARTNER_PORTAL_SHELL_003 ⛔ | ⛔ | Chưa có | M4 |
| 4.2 | Portal IA: 9 top-level routes | NS / N/A | UI_DASHBOARD_001 ✅ · UI_PARTNER_PORTAL_SHELL_001 ✅ | 🟡 | Các route đang có load đúng; `/training` chưa deploy; chưa có TC đối chiếu đủ 9 route PRD | M4 |
| 4.3 | Dashboard / Home | NS / NS | API_DASHBOARD_DATA_001/002/003 ✅ · UI_DASHBOARD_002/003/005/007 ✅ · API_DASHBOARD_DATA_008 ❌ · API_E2E_DEAL_LIFECYCLE_001/002 ❌ (bước 6) · UI_DASHBOARD_004 ⛔ · UI_MY_CLIENTS_001 ⛔ · UI_COMMISSIONS_008 ⛔ | ❌ | KPI cards, tier progress, no-vanity chạy; lộ field SA (`approvalChain`, `requiredApprovers`…) + `__v`, `schemaVersion` (BUG-API-046/047); Action Required luôn "all caught up"; Blazey chưa có | M4 |
| 4.6 | My Clients | NS / NS | API_CLIENT_HEALTH_MSP_001 ✅ · UI_MY_CLIENTS_002 ✅ · UI_MY_CLIENTS_008 ✅ · UI_MY_CLIENTS_003 ❌ · UI_MY_CLIENTS_009 ❌ · API_CLIENT_HEALTH_MSP_010 ❌ · API_CLIENT_HEALTH_MSP_002 ⛔ · UI_MY_CLIENTS_001/004/007/010 ⛔ | ❌ | List + filter health chạy; chi tiết thiếu renewal, CSM, usage (BUG-UI-023/024/025); search theo tên không ra (BUG-UI-027); id sai format trả 404 thay 400 (BUG-API-042); chưa có renewal CTA, expansion, filter "Renewal this quarter", Blazey | M4 |
| 4.7 | Commissions & Payouts (portal) | Done / NS | API_COMMISSIONS_PAYOUTS_002 ✅ · API_COMMISSIONS_PAYOUTS_016 ✅ · UI_COMMISSIONS_002 ✅ · API_COMMISSIONS_PAYOUTS_003/004/012 ⛔ · UI_COMMISSIONS_003/004/005/007/009 ⛔ | 🟡 | Trang + API ledger + tổng earned/pending/paid chạy; dispute, waiver, trace, clawback, payout details chưa kiểm được vì staging chưa có commission (BUG-API-057/059) | M5 |
| 4.8 | Training & Certification Module | NS / NS | UI_TRAINING_001/002/003 ⛔ | ⛔ | Trang Training chưa deploy | M5 stretch |
| 4.9 | Resources: co-branded + sandbox | NS / NS | API_RESOURCES_SANDBOX_001/002/003 ⛔ · UI_RESOURCES_001–005 ⛔ | ⛔ | `/resources` chỉ có Commission Rates + Territories | M5 stretch |
| 4.9a | Sandbox Demo Tenant + Reset | NS / NS | (cùng TC với 4.9) ⛔ | ⛔ | Chưa có | M5 stretch |
| 4.11 | MSP Invoice & Refund | NS / NS | — | ➖ | Chưa có TC | M5 stretch |
| 4.12 | Partner-facing Activity Log | NS / NS | — | ➖ | Chưa có TC | M4 |
| 5.1a | Partner Application Review | NS / NS | API_ACCOUNT_MANAGEMENT_002/003/004 ✅ · UI_SA_PARTNER_MODULE_003 ✅ · E2E onboarding 12060703 / 2061703 ✅ (26/10) · UI_SA_PARTNER_MODULE_004/005/006 ⛔ | ✅ | Quyết định 03/11: approval chain "N người duyệt" là đủ — add đúng người duyệt (SA, Finance, Director…) thì bao trọn 3 bước PRD B3. Việc kèm: viết lại UI_SA_PARTNER_MODULE_004–006 theo approval chain (QA); update PRD B3 (M6) | Done |
| 5.2a | Deal Protection Auto-Extend | NS / Done | API_DEAL_REGISTRATION_PIPELINE_016 ✅ · UI_MY_PIPELINE_031 ❌ · API_DEAL_REGISTRATION_PIPELINE_005/006/007 ⛔ | ❌ | API xin gia hạn thủ công có; nút "Request extension" mở Deal Detail thay vì form (BUG-UI-021); cron auto-extend / hết hạn / chặn gia hạn lần 2 chưa kiểm được | M4 |
| 5.4 | Territory Management | NS / Done | API_TERRITORIES_001–004 ✅ · UI_SA_PARTNER_MODULE_012 ⛔ | 🟡 | BE có; màn SA `/partners/territory` đã có trên stgsa (thấy 03/11), UI_SA_PARTNER_MODULE_012 cần viết / chạy lại; rule Exclusive / Preferred khi đăng ký deal chưa kiểm | M4 |
| 5.5 | SA Analytics Dashboard | NS / NS | UI_SA_PARTNER_MODULE_011 ✅ · API_PIPELINE_MANAGEMENT_012/013 ✅ | ✅ | — | Done |
| 5.6 | SA Commission Ledger + Approval | NS / Done | API_COMMISSIONS_PAYOUTS_007 ⛔ · UI_COMMISSIONS_003/006 ⛔ | ⛔ | Chưa có commission để duyệt; UI duyệt 2 người (> $10K) chưa deploy | M5 |
| 6.2 | Opportunity attribution block | N/A / NS | API_DEAL_REGISTRATION_PIPELINE_008/018/019/020 ✅ · API_CRM_INTEGRATION_001 ⛔ · API_TENANT_PROVISIONING_ATTRIBUTION_007 ⛔ | 🟡 | Rate + rateTableVersion được khoá trên deal lúc approve; Won/Lost phát event; opportunity trên dogfood CRM chưa kiểm được (phụ thuộc 10.2) | M4 |
| 7.2 | Reseller billing (billing.model='reseller') | N/A / NS | API_DEAL_REGISTRATION_PIPELINE_002 ✅ · API_ACCOUNT_MANAGEMENT_006 ✅ · API_TENANT_PROVISIONING_ATTRIBUTION_003 ⛔ · API_COMMISSIONS_PAYOUTS_011 ⛔ | 🟡 | Lưu billing model reseller có; invoice gửi cho reseller chưa kiểm được (provision không tạo invoice, BUG-API-057) | M4 |
| 7.3 | MSP Provisioning Flow | NS / NS | API_CLIENT_HEALTH_MSP_006 ⛔ · UI_MY_CLIENTS_005/006 ⛔ | ⛔ | Chưa có | M5 stretch |
| 7.4 | Expansion Close | NS / NS | API_COMMISSIONS_PAYOUTS_001 ⛔ · API_TENANT_PROVISIONING_ATTRIBUTION_004/005/006 ⛔ | ⛔ | Chưa có | M5 stretch |
| 8.6 | Redis Caching Keys | N/A / NS | API_COMMISSIONS_PAYOUTS_006 ✅ · API_COMMISSIONS_PAYOUTS_014 ⛔ | 🟡 | Đổi rate tạo version mới + cache có; invalidate cache chưa kiểm được | M4 |
| 9.2 | MSP Access Scope + ScopeGuard | N/A / NS | API_AUTH_ACCESS_CONTROL_005/006 ⛔ · API_CLIENT_HEALTH_MSP_003/004/005/009 ⛔ · UI_MY_CLIENTS_006 ⛔ | ⛔ | Chưa có | M5 stretch |
| 9.3 | Data Residency (PDPL/PDPA) | N/A / NS | API_SECURITY_COMPLIANCE_003 ⛔ | ⛔ | Chưa có lưu dữ liệu theo region | M5 stretch |
| 10.2 | Dogfood CRM Bridge | N/A / NS | API_CRM_INTEGRATION_001–005 ⛔ | ⛔ | Chưa có. *(API_DEAL_REGISTRATION_PIPELINE_010 PASS chỉ kiểm event `deal.approved` được phát, không kiểm CRM)* | M4 |
| 10.6 | Portal Subapps Batch 1 (tổng hợp) | NS / N/A | — | ➖ | Xong khi 4.3, 4.4, 4.5, 4.6 xong | M5 |
| 10.7 | Portal Subapps Batch 2 (tổng hợp) | NS / N/A | — | ➖ | Xong khi 4.7, 4.8, 4.9, 4.10 xong (4.8, 4.9 ở stretch) | M5 stretch |
| 10.8 | SA subapp (tổng hợp) | NS / N/A | — | ➖ | Xong khi các màn §5 xong | M5 |
| 10.9 | SA Analytics + Commission Ledger (tổng hợp) | NS / N/A | — | ➖ | 5.5 đã xong; xong khi 5.6 xong | M5 |
| 10.10 | Blazey Partner Assistant | NS / N/A | UI_DASHBOARD_008/009 ⛔ | ⛔ | Chưa có | M5 stretch |
| OQ-8 | Training Platform: build vs buy | N/A / NS | — | ➖ | Cần quyết định trước (chặn 4.8) | M5 stretch |
| OQ-18 | Rate-Table Change Retroactivity | N/A / NS | UI_SECURITY_COMPLIANCE_004 ⛔ | ⛔ | Chưa kiểm được | M5 |
| 13.1 | Published Plan Selection at Onboarding | NS / NS | UI_MY_PIPELINE_046 ✅ · API_PARTNER_PORTAL_014 ✅ · API_PARTNER_PORTAL_009 ✅ (04/11) | ✅ | Chọn plan ở bước Plan của wizard: plan có sẵn (chỉ plan published edition chuẩn; draft / archived bị từ chối) hoặc Custom (13.2 / 13.3). Câu chữ "sau khi Won" trong file requirement đã cũ (`PRD_CHANGES_vi.md` D5) | Done |
| 13.2 | Custom Plan Request | NS / NS | — | ➖ | Chưa có TC | M5 |
| 13.3 | Partner Request New Plan Form | NS / NS | — | ➖ | Chưa có TC | M5 |
| 13.4 | Plan & Catalog Activation Rule | NS / NS | API_PLAN_CATALOG_001 ✅ (26/11) | 🟡 | Rule đổi thành 1 plan published mỗi edition cho mỗi quốc gia (PRD_CHANGES D7, 26/11); cố ý kiểm nhẹ — không test publish plan thứ 2 và nửa Custom | M4 |
| 13.5 | Plan Request Processing Flow | NS / NS | — | ➖ | Chưa có TC | M5 |
| 13.6 | Plan-Assigned Indicator (PP031) | NS / NS | — | ➖ | Chưa có TC | M5 |
| 13.7 | Edit Custom Plan (SA) | NS / NS | — | ➖ | Chưa có TC | M5 |
| 13.8 | No-Edit-After-Publish (bump-version) | NS / NS | — | ✅ | Không có TC; quan sát 09/10: catalog có version (v6 archived, v7 draft) | Done |
| 13.9 | Change Plan for Tenant | NS / NS | — | ➖ | Chưa có TC | M5 |
| 13.10 | Change Plan Billing ↔ Tenant Sync | N/A / NS | — | ➖ | Chưa có TC | M5 |
| 13.11 | Commission on Change Plan | N/A / NS | — | ➖ | Chưa có TC | M5 |

*NS = Not Started (theo file 25/09).*

---

## 3. Feature file ghi **Done** nhưng TC đang FAIL — có nhưng sai PRD

| Feature (file Done) | TC FAIL (lần chạy) | Sai ở đâu | Bug |
|---|---|---|---|
| 4.5 My Pipeline (Partner Portal `/deals`) | UI_MY_PIPELINE_015 (27/10) | Activity Log hiện user id thay vì tên người duyệt | BUG-UI-015 |
| | UI_MY_PIPELINE_025 (27/10) | Bấm "+ Add Filter" không thêm dòng filter | BUG-UI-017 |
| | UI_MY_PIPELINE_028 (27/10) | Drawer không có nút thêm note | BUG-UI-018 |
| | UI_MY_PIPELINE_029 (27/10) | Drawer không có upload document | BUG-UI-019 |
| | UI_MY_PIPELINE_030 (27/10) | Drawer không hiện BlazeUp rep được gán | BUG-UI-020 |
| 3-D / 5.2 / 5.2b Conflict & duyệt deal | UI_MY_PIPELINE_005 (27/10) | Wizard không cảnh báo domain đang thuộc deal active khác | BUG-UI-034 |
| | UI_SA_PARTNER_MODULE_002 (27/10) | Quyết định conflict không có prospect confirmation | BUG-UI-028 |
| 4.4 / 4.4a Đăng ký deal | API_DEAL_REGISTRATION_PIPELINE_039 (27/10) | Currency sai format vẫn tạo deal 201; 'ABC' (không phải ISO 4217) được nhận | BUG-API-048, 049 |
| 4.1 Portal shell | UI_PARTNER_PORTAL_SHELL_002 (27/10) | Tràn ngang ở 375px: `/deals` 336px, `/commissions` 210px | BUG-UI-002, 022 |
| 9.4 Audit trail | UI_SECURITY_COMPLIANCE_002 (27/10) | Audit Log mục Partner không có sự kiện của partner vừa thao tác | BUG-UI-031 |
| 3-A / 7.1 Referral + 3-B Reseller (E2E) | UI_E2E_DEAL_LIFECYCLE_002 (26/10) | Bước 5/8: SA Mark as Won xong dòng deal vẫn APPROVED | — |
| | UI_E2E_DEAL_LIFECYCLE_001 (26/10) | Bước 6/8 assert field BE `actualAcvCents` (1200 thay vì 120000). Test UI không được assert field BE → **không phải bug**; viết lại bước 6 (so số tiền ở summary wizard với bảng) | ~~BUG-UI-030~~ |
| | API_E2E_DEAL_LIFECYCLE_001 / 002 (26/10) | Bước 5–6: expected cũ đòi quy đổi ACV sang USD → **không phải bug** theo D2, sửa expected (~~BUG-API-055, 056~~). Còn invoice 404 | BUG-API-059 |

## 4. TC FAIL khác (API) — thuộc feature đã Done trong file

| TC FAIL (27/10) | Sai ở đâu | Feature | Bug |
|---|---|---|---|
| API_AUTH_ACCESS_CONTROL_009, API_PARTNER_TEAM_005 | Login bằng mật khẩu cũ trả 400 thay vì 401 | 9.1 Partner auth | BUG-API-045 |
| API_PARTNER_TEAM_003, 004 | `/directory/users/{id}/deals` bỏ qua `partnerId`; partnerId không tồn tại vẫn trả 200 | 4.10 Partner team | BUG-API-054, 058 |
| API_PARTNER_TEAM_010 | SA khoá user nhưng partner admin mở lại được | 4.10 Partner team | BUG-API-053 |
| API_PARTNER_USERS_018 | Enable user INVITED trả 200 thay vì 409 | 4.10 Partner team | BUG-API-052 |
| UI_SA_PARTNER_MODULE_016 | Partner bị suspend không có Partner actions → không Reactivate được | 5.1 Partner Directory | BUG-UI-033 |

---

## 5. M4 · Sprint 4 (02/11 → 15/11)

**5a. Bug chặn flow (làm trước):**
- Chuỗi bill → payment → commission: BUG-API-057 (provision không tạo invoice), BUG-API-059 (API invoice 404) — chặn 7.2, 4.7, 5.6.
- Mark as Won: form bắt Admin Password (BUG-UI-035); E2E Referral bước 5 deal vẫn APPROVED.
- SA Audit Log mất sự kiện Partner (BUG-UI-031).

**5b. Feature (17 mục):**
- ❌ sửa cho đúng: 1.3, 3-C, 4.3, 4.6, 5.2a.
- 🟡 làm nốt phần thiếu: 2.4 (FE), 4.2, 5.4 (FE), 6.2, 7.2, 8.6.
- ⛔ / ➖ làm mới: 2.1a, 3-H, 10.2, 4.12, 13.1, 13.4.

**5c. Feature Done nhưng sai (mục 3) — ưu tiên trong M4:** My Pipeline (BUG-UI-015, 017), cảnh báo domain (BUG-UI-034).

## 6. M5 · Sprint 5 (16/11 → 29/11)

**6a. Core (14 mục):** 4.7, 5.6, 10.9, OQ-18, 13.2, 13.3, 13.5, 13.6, 13.7, 13.9, 13.10, 13.11, 10.6, 10.8.

**6b. Bug còn lại:** mục 3 (BUG-UI-018/019/020, 028, 002/022, BUG-API-048/049) + mục 4 (BUG-API-045, 052, 053, 054, 058, BUG-UI-033).

**6c. Stretch (13 mục, cuối S5):** 3-F, 7.4, 3-G, 4.11, 7.3, 9.2, 4.8, OQ-8, 4.9, 4.9a, 10.10, 9.3, 10.7 (10.7 là mục tổng hợp, chỉ xong khi 4.8 + 4.9 xong).

## 7. Việc QA cần làm thêm để đánh giá đủ

- **17 mục chưa có TC** (mục 2, ký hiệu ➖) — viết TC cho 13.1, 13.4 (M4) và cụm 13.x còn lại (M5); 4.12 khi FE có màn.
- **TC còn thiếu:** API_CERTIFICATIONS_SA_001 (SA grant certification) đang NOT_STARTED; chưa có TC đối chiếu đủ 9 route của 4.2.
- **Viết lại theo approval chain:** UI_SA_PARTNER_MODULE_004–006 (đang viết theo FSM 3 bước cố định — quyết định 03/11: dùng "N người duyệt"). Hiện chưa có TC riêng cho hành vi approval chain: các TC chỉ dùng nó làm setup (ghim 1 người duyệt = QA approver); UI_SA_PARTNER_MODULE_013 chỉ kiểm panel "0 / N approved".
- **Viết lại theo nguyên tắc UI / BE độc lập:** bước 6 của UI_E2E_DEAL_LIFECYCLE_001 / 002 (đang assert `actualAcvCents`); UI_SECURITY_COMPLIANCE_003 (expected theo danh sách field ở `PRD_CHANGES_vi.md` D3).
- **Chạy lại khi build mới:** các TC ⛔ của 5.4 (màn territory), 4.7 / 5.6 (khi có commission).

## 8. Cần quyết định sớm (đầu S4)

| # | Câu hỏi | Liên quan |
|---|---|---|
| 1 | ~~Approval chain "N người duyệt" đã đủ, hay phải 3 bước theo PRD B3?~~ **Chốt 03/11: N người duyệt là đủ.** | 5.1a |
| 2 | ~~Wizard bước 1 hỏi thêm Country, Headcount, Logo URL, Phone, Title~~ **Chốt: là chủ đích** (`PRD_CHANGES_vi.md` D3); BUG-UI-032 đã CLOSE | BUG-UI-032 |
| 2b | ~~ACV tính bằng USD hay cents?~~ **Chốt: theo đơn vị của plan (field `currency`)** (`PRD_CHANGES_vi.md` D2) → BUG-UI-030, BUG-API-055/056 không phải bug | BUG-UI-030, BUG-API-055/056 |
| 3 | Conflict resolution có cần ghi prospect confirmation? | BUG-UI-028 |
| 4 | Deal Detail: notes, documents, BlazeUp rep — làm trong đợt này hay phase sau? | BUG-UI-018/019/020 |
| 5 | Portal IA: 9 route theo PRD gồm những route nào cần có? | 4.2 |
| 6 | CRM bridge: dogfood CRM đã có API nhận opportunity chưa? | 10.2 |
| 7 | Training platform: build hay buy? (chặn 4.8) | OQ-8 |

## 9. M6 · Sprint 6 (30/11 → 06/12) — chỉ review

- Regression P1 + E2E Reseller và Referral trên staging.
- UAT/demo với PO, sign-off.
- Cập nhật PRD theo `PRD_CHANGES_vi.md` (D1–D4) và file requirement (cột FE/BE + Test Case IDs).
- Mục M4–M5 chưa xong: báo lead ngay đầu S6 kèm % thực tế.
