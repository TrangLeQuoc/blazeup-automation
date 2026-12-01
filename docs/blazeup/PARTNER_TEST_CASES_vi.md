# Partner Platform — Kế hoạch Test (Automation)

> Sinh tự động từ test plan. TC NOT_STARTED chỉ hiện tên; BLOCKED hiện lý do block; PASSED/FAILED hiện đầy đủ mô tả, các bước (kèm expected mỗi bước), expected tổng, và ghi chú.

## 0. TC còn THIẾU (Figma design có, plan chưa có TC)

Các workflow partner-management phía SA này có design Figma "Ready for dev" (`design_partner/…`, `[PN…]`) nhưng **chưa có TC tương ứng**. Đề xuất thêm vào plan, rồi automate khi UI deploy.

> Các candidate trước đây giờ đã thành **TC documented** nên đã bỏ khỏi danh sách này: PN002 → `SA_PARTNER_MODULE_013`, PN014 → `_014`, PN015 → `_015`, PN016 → `_016`, PN004 → `_017`, PN005 → `_018`, PN027 (request-info) → `_019`, PN013 (clawback) → `COMMISSIONS_010`.

| Design | TC đề xuất |
|---|---|
| PN011 Mark deal Won → trigger commission | SA mark-won (UI) [+ API commission-calc] |
| PN019 Mark deal Lost | SA mark-lost (UI) |
| PN027 Review custom plan request | SA review/respond custom-plan request |
| PN028 Propose co-sell split override (ACV > $100K) | SA co-sell split override |

## 1. UI

### UI · COMMISSIONS

#### PARTNER_UI_COMMISSIONS_001
**Mô tả:** Projection commission trong wizard đăng ký cập nhật ngay khi giá trị deal đổi (PRD §4.4). Build này không nhập ACV trực tiếp — ACV = giá plan × số seat — nên đổi giá trị qua số seat. Không submit, không tạo deal.
**Setup (điều kiện):** Partner dùng chung; mở wizard, hoàn tất bước 1, chọn plan đầu tiên.
**Các bước:**
1. 10 seat → projection = rate × Estimated ACV.
   → Kỳ vọng: bước 2 hiện Estimated ACV, "Rate (<tier>) n%" (+ "Bonus program n%" nếu tier có) và "Projected commission (Total rate x Estimated ACV)" = (rate + bonus) × ACV.
2. 20 seat → ACV gấp đôi và projection đổi theo, không rời bước.
   → Kỳ vọng: Estimated ACV ×2; projected commission = rate × ACV mới; vẫn ở "Step 2 of 3".
**Kỳ vọng tổng:** partner thấy commission deal sẽ được, tính lại ngay khi giá trị đổi.
**Ghi chú:** PASSED 2026-11-04 (TC 12060301). Bước 2 giờ có thêm dòng "Bonus program n%" dưới rate (Advanced: 15% + 3%) và projection dùng TỔNG (18% × ₹24,000 = ₹4,320); ngày 2026-11-03 TC chỉ đọc 15% nên kỳ vọng ₹3,600. PASSED 2026-10-23 (TC 12060301: ₹24,000 → ₹48,000 với Rate 10% · Registered, projection ₹2,400 → ₹4,800). Trước đây BLOCKED (2026-07-27: khi đó chưa có rate; nay đã hiện). Negative: N/A — số seat là input giá trị duy nhất.
#### PARTNER_UI_COMMISSIONS_002
**Mô tả test:** Mở trang Commissions và xác nhận summary totals (earned/pending/paid) + các ledger status tab render. Read-only: hoạt động cả khi ledger rỗng (amount có thể $0) — kiểm cấu trúc trang, không phụ thuộc dữ liệu cụ thể.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner; mở `/commissions` qua shell và chờ READY_MARKER "Commissions"; chờ data settle.
**Các bước:**
1. 4 summary total render, mỗi cái có giá trị $.
   → Expected: card **Earned YTD**, **Pending**, **Paid YTD**, **Clawback amount** đều hiển thị $ (vd $0.00 USD khi ledger rỗng). (Đổi nhãn trong redesign 2026-10-22; trước là Pending Payout / Paid YTD / Total Earned / Clawback Risk.)
2. Tất cả ledger status tab hiển thị.
   → Expected: **All / Earned / Pending / Approved / Paid / Disputed / Clawback**.
**Expected (tổng):** Trang Commissions render summary totals + tất cả ledger tab (không phụ thuộc số commission).
**Ghi chú:** PASSED — verified 2026-07-28 (TC 12060302). Content-test COMMISSIONS đầu tiên — dựng nền page-object `CommissionsPage` (summary cards, ledger tabs). Ledger rỗng hiện "No commissions yet" (partner chưa có deal won). Negative: N/A — view read-only. Idempotency: N/A — read-only.
#### PARTNER_UI_COMMISSIONS_003
**Mô tả:** Một commission đã trả mang đủ dấu vết từ lúc chốt deal tới lúc thanh toán. Ledger không mở màn chi tiết nào (probe 2026-11-16), nên dấu vết nằm ngay trên dòng: deal áp dụng, base × rate = amount, ngày trả, người duyệt và hạn clawback — và deal áp dụng là deal Won trên trang Deals. Chỉ so các giá trị hiển thị với nhau, không so với field BE.
**Setup (điều kiện):** Partner Referral cố định (`PARTNER_REFERRAL_*`) ở Commissions → Paid (BLOCKED khi chưa có commission PAID). Chỉ đọc.
**Các bước:**
1. Đọc dòng đầu tiên của tab Paid.
   → Kỳ vọng: COMMISSION, APPLIED DEAL, TYPE, AMOUNT, PAYOUT DATE, RATE, BASE, CLAWBACK EXPIRY, APPROVED BY, STATUS đều có giá trị (không có "—"); STATUS PAID.
2. So AMOUNT với BASE × RATE.
   → Kỳ vọng: bằng nhau (tới cent), cùng một loại tiền.
3. So các ngày.
   → Kỳ vọng: CLAWBACK EXPIRY sau PAYOUT DATE.
4. Tìm thao tác trên dòng.
   → Kỳ vọng: commission đã trả không có ⋮.
5. Mở tab Accrued, đọc dòng đầu tiên.
   → Kỳ vọng: PAYOUT DATE "—" và APPROVED BY "—" (chưa trả, chưa duyệt); bỏ qua nếu không có dòng accrued.
6. Deals → Won: tìm mã APPLIED DEAL.
   → Kỳ vọng: deal có trong danh sách với STATUS WON.
**Teardown:** không có — chỉ đọc.
**Kỳ vọng tổng:** chỉ từ ledger, partner lần ngược được commission đã trả về deal won của nó và kiểm được phép tính.
**Ghi chú:** PASS 2026-11-16 (TC 12060303; C#… trên D#76C05: $1,200 × 12% = $144, trả ngày 5/11/2026, hạn clawback 3/2/2027). Trước đây BLOCKED vì ledger rỗng (tới đầu tháng 11); giờ partner Referral đã có dòng paid (do E2E_REFERRAL_002 và các TC commission để lại). Đổi tab thì danh sách tải lại — TC chờ STATUS của dòng đầu khớp với tab.
#### PARTNER_UI_COMMISSIONS_004 — BLOCKED (thiếu data ledger)
**Intent:** Submit commission dispute từ 1 ô text trên 1 dòng commission.
**Lý do block:** Giống _003 — không có commission row để dispute (ledger rỗng). **v1: row dispute được là row `ACCRUED` tạo bởi accrual `payment.succeeded`** (không phải Won deal). **Unblock:** `COMMISSION_ACCRUAL_ENABLED=true` + deal referral/co-sell đã WON + event payment-succeeded → có row accrued để dispute.
#### PARTNER_UI_COMMISSIONS_005 — BLOCKED (thiếu data ledger)
**Intent:** Submit product-failure waiver request kèm evidence, gắn vào 1 dòng commission/clawback.
**Lý do block (v1 — feature chưa build):** **Product-failure waiver KHÔNG có ở v1** (LLD `commission-recurring-accrual` §12: waiver/`clawback_waiver_credit` thuộc payout phase chưa build; enum `reason` của adjustment chỉ có `clawback|refund|manual`). Kèm theo ledger rỗng. → Vẫn BLOCKED vì thiếu feature waiver, không chỉ thiếu data. **Unblock:** BE ship waiver path VÀ có row accrued/clawback (accrual flow, xem _003).
#### PARTNER_UI_COMMISSIONS_006 — BLOCKED (UI + data chưa có) — Security
**Intent:** Duyệt payout commission **> $10K** — bắt buộc **two-eye approval** (1 người không tự duyệt khoản lớn).
**Lý do block:** Cần (a) 1 payout >$10K đang chờ duyệt — mà cần Won deal → commission → payout (ledger rỗng, block như _003), và (b) UI two-eye approval (SA-side, design PN012) **chưa deploy** staging. Unblock khi có cả data payout + UI two-eye.
#### PARTNER_UI_COMMISSIONS_007 — BLOCKED (UI config SA-side chưa deploy)
**Ở đâu:** theo design (PN021), clawback **policy/waiver** là **SA-side** — stgsa → Partners → Commission → Commission configuration → **Clawback settings** + **Waiver Review Queue** (không phải trang Commissions của partner portal). Design ready-for-dev.
**Intent:** Display Clawback notification — policy terms + product-failure waiver path hiển thị (thông tin nhạy cảm được mask).
**Lý do block:** View Commission **configuration** phía SA (chứa Clawback settings + Waiver Review Queue) **chưa deploy trên staging** (re-verify 2026-07-30, giống _009/_010: không có entry "View configuration" trên `/partners/commissions`, route config 404). Ghi chú cũ ở đây check nhầm trang partner-portal `/commissions` (tab "Clawback" chỉ filter ledger rỗng) — trải nghiệm clawback-policy/waiver thật là SA-side theo PN021. Unblock khi FE deploy view Commission configuration.
#### PARTNER_UI_COMMISSIONS_008 — BLOCKED (feature Blazey AI)
**Intent:** Hỏi trợ lý AI Blazey câu về commission → nhận trả lời đúng ngữ cảnh (deal/tier/rate của chính partner, không lộ partner khác) kèm next-step actionable.
**Lý do block:** Phụ thuộc **Blazey AI assistant** (feature AI defer) + data commission context thật. Assistant chưa có/không test được trên build hiện tại, ledger rỗng (không có context). Unblock khi Blazey ra + có commission data.
#### PARTNER_UI_COMMISSIONS_009 — BLOCKED (không tìm thấy UI) — Security
**Intent:** Sửa payout/banking details theo region → chỉ hiện payment methods đúng region; dữ liệu nhạy cảm được mask.
**Lý do block:** Không tìm thấy UI edit payout/banking details trên build partner — `/commissions` chỉ là ledger read-only; màn payout-details/settings (theo region) chưa định vị được. Cần UI payout-details + region fixtures. Unblock khi có màn payout-details.
#### PARTNER_UI_COMMISSIONS_010
**Mô tả:** Partner thấy gì khi một commission bị clawback: dòng có status CLAWBACK, vẫn hiện khoản đã bị thu hồi, không có thao tác nào, và không còn nằm trong Paid. Automation không tạo được tình huống trong plan (khách churn sớm); việc SA clawback đã có PARTNER_UI_SA_PARTNER_MODULE_030.
**Setup (điều kiện):** Partner Referral cố định ở Commissions → Clawback (BLOCKED khi Clawback (0)). Chỉ đọc.
**Các bước:**
1. Clawback (N) → liệt kê mọi dòng (qua mọi trang).
   → Kỳ vọng: N dòng; mọi STATUS ở trang 1 là CLAWBACK.
2. Đọc từng dòng clawback.
   → Kỳ vọng: AMOUNT, BASE, RATE, PAYOUT DATE và APPROVED BY có giá trị (đã được trả trước khi bị thu hồi).
3. Tìm thao tác trên dòng.
   → Kỳ vọng: không có ⋮ — commission đã clawback không dispute được.
4. Tab Paid → liệt kê mọi mã.
   → Kỳ vọng: không mã clawback nào còn nằm trong Paid.
**Teardown:** không có — chỉ đọc.
**Kỳ vọng tổng:** clawback hiện với partner thành dòng CLAWBACK đã đóng, tách khỏi commission đã trả.
**Ghi chú:** PASS 2026-11-16 (TC 12060310, 5 dòng clawback). Trước đây BLOCKED (không có commission + không có UI clawback); từ đầu tháng 11 SA clawback được commission đã trả (SA_PARTNER_MODULE_030) và partner Referral có sẵn dòng clawback. Không assert: card "Clawback amount" — card này là mức rủi ro clawback (commission đã trả còn trong hạn, = Paid YTD), không phải tổng các dòng đã bị thu hồi; COMMISSIONS_013 đã so các card với API.
#### PARTNER_UI_COMMISSIONS_011 — BLOCKED (cần reseller partner + Won reseller deal)
**Intent:** Với reseller deal đã Won, commission hiện **rate reseller** (không phải referral/co-sell), nhãn ghi rõ reseller.
**Lý do block (SUPERSEDED bởi v1 — reseller không có commission row):** **v1 loại reseller khỏi accrual** — `ACCRUABLE_DEAL_TYPES = {REFERRAL, CO_SELL}`, reseller theo model margin (LLD `commission-recurring-accrual` §7). Nên reseller deal **không sinh commission row nào**, và không có "rate reseller" trong ledger để kiểm. → Premise TC không còn đúng; DROP, hoặc re-scope về assertion API ở `COMMISSIONS_PAYOUTS_011` ("reseller WON + payment → không có row ACCRUED"). Kinh tế reseller = margin lúc invoice, ngoài ledger accrual.
#### PARTNER_UI_COMMISSIONS_012 — BLOCKED (cần reseller partner + Won reseller deal)
**Intent:** Khi reseller deal close, invoice xuất **cho partner entity** (không phải end-client); số tiền = reseller rate × deal value; không lộ billing của end-client.
**Lý do block (ngoài scope accrual v1):** Đây là **invoicing/billing** reseller, không phải engine commission-accrual (vốn loại reseller — xem _011). v1 `commission-recurring-accrual` không cover invoice reseller, và không có UI invoice/billing trên build partner. → Không giải quyết được qua accrual flow; giữ BLOCKED theo feature invoice/billing reseller (tách khỏi commission accrual). Pipeline payout/billing chưa build (LLD §12).
#### PARTNER_UI_COMMISSIONS_013
**Mô tả:** Mỗi card tổng ở /commissions hiện đúng field của nó trong `GET …/partner/portal/commissions/summary`: Earned YTD ↔ earnedYtdCents, Pending ↔ totalPendingCents, Paid YTD ↔ totalPaidCents, Clawback amount ↔ clawbackExposureCents.
**Setup (điều kiện):** Channel partner mở /commissions; ghi lại response summary trang tải.
**Các bước:**
1. Earned YTD / Pending / Paid YTD / Clawback = các field của API.
   → Kỳ vọng: số tiền mỗi card bằng field của nó.
**Kỳ vọng tổng:** các card hiện đúng số liệu của sổ commission.
**Ghi chú:** PASSED 2026-10-30 (TC 12060313) — 34 / 34 / 0 / 0. Đơn vị: các field "*Cents" trên staging đang chứa đơn vị NGUYÊN (một dòng commission có `acvCents` 480 cạnh `gatewayAmountMinorUnits` 48000 — cùng họ BUG-UI-030) và card in thẳng ra thành đô; TC chấp nhận giá trị field HOẶC field / 100, nên chỉ kiểm card nào hiện field nào và vẫn đúng khi BE lưu cent thật.
#### PARTNER_UI_COMMISSIONS_014
**Mô tả:** Số đếm của từng tab trạng thái bằng `GET …/partner/portal/commissions/stats`, và mở một tab thì chỉ liệt kê commission của trạng thái đó (tab trống không liệt kê gì).
**Setup (điều kiện):** Channel partner mở /commissions; ghi lại response stats trang tải.
**Các bước:**
1. (N) của từng tab bằng …/commissions/stats.
   → Kỳ vọng: All = total; Earned / Accrued / Pending / Approved / Paid / Disputed / Clawback = byStatus earned / accrued / pending_approval / approved / paid / disputed / clawback.
2. Mỗi tab liệt kê đúng commission của nó, tất cả cùng trạng thái đó.
   → Kỳ vọng: với từng tab, số dòng = (N) của tab và STATUS mọi dòng là trạng thái đó.
**Kỳ vọng tổng:** các tab đếm và lọc sổ commission đúng.
**Ghi chú:** PASSED 27/11/2026 (run_20261127_173109) sau khi sửa automation: bảng giữ dòng của tab trước khoảng 0,6 giây sau khi bấm tab, nên bước 2 giờ chờ đúng dòng của tab (`wait_tab_rows`) rồi mới đọc — lỗi ngày 26/11 ("Disputed hiện dòng PAID") là do đọc sớm, không phải lỗi sản phẩm. Trước đó: PASSED 2026-10-30 (TC 12060314) — 1 commission (ACCRUED); các tab khác trống.
#### PARTNER_UI_COMMISSIONS_015
**Mô tả:** ⋮ của một commission → Dispute mở dialog "Raise a Dispute" với đúng số tiền của commission đó; ô Reason bắt buộc (Submit Dispute bị khoá khi trống hoặc chỉ có khoảng trắng) và tối đa 2000 ký tự; Cancel đóng dialog mà không gửi gì. KHÔNG BAO GIỜ submit: partner dùng chung chỉ có một commission thật, gửi dispute sẽ đưa nó khỏi ACCRUED và ảnh hưởng mọi test khác.
**Setup (điều kiện):** Channel partner ở /commissions, có ≥ 1 commission (không thì BLOCKED); đọc STATUS / AMOUNT dòng đầu và Disputed (N); ghi lại mọi request ghi dữ liệu từ đây.
**Các bước:**
1. Menu ⋮ của dòng có Dispute.
   → Kỳ vọng: menu có "Dispute".
2. Dispute mở 'Raise a Dispute' đúng số tiền, ô lý do trống.
   → Kỳ vọng: "Disputing commission of <AMOUNT của dòng>"; bộ đếm 0/2000; Submit Dispute bị khoá.
3. Lý do chỉ có khoảng trắng không mở khoá Submit.
   → Kỳ vọng: Submit Dispute vẫn bị khoá.
4. Lý do tối đa 2000 ký tự.
   → Kỳ vọng: gõ 2001 ký tự chỉ giữ 2000; bộ đếm 2000/2000.
5. Cancel → không gửi gì, commission không đổi.
   → Kỳ vọng: dialog đóng; không có request ghi nào; STATUS và Disputed (N) như cũ.
**Kỳ vọng tổng:** dialog dispute đúng và có ràng buộc, huỷ thì không thay đổi gì.
**Ghi chú:** PASSED 27/11/2026 sau khi sửa automation: các bước giờ dùng dòng đầu tiên CÓ menu ⋮ (dòng Disputed và Paid không có) — ngày 26/11 dòng 0 là C#3D9AB Disputed $34, còn ⋮ được mở là của C#04855 Accrued $48, nên "$48 ≠ $34" là so 2 commission khác nhau. Trước đó: BLOCKED 2026-11-04 (TC 12060315): commission duy nhất của partner dùng chung đã ở DISPUTED (không phải do TC này — TC không bao giờ submit) và dòng disputed không có menu ⋮, nên không còn gì để mở dispute. Cần 1 commission ACCRUED trên partner dùng chung. PASSED 2026-10-30 (TC 12060315) — commission C#3D9AB ACCRUED $34; menu chỉ có Dispute. Gửi dispute thật (và SA xử lý) cần một commission tạm — chưa phủ.
#### PARTNER_UI_COMMISSIONS_016
**Mô tả:** Group By Status / Type ở Commissions giữ đủ commission và xếp giá trị giống nhau liền nhau (không có tiêu đề nhóm), ghi lên URL (`?group=status|commissionType`); None trở về danh sách thường.
**Setup (điều kiện):** Channel partner ở /commissions, có ≥ 1 commission (không thì BLOCKED).
**Các bước:**
1. Group By Status.
   → Kỳ vọng: `?group=status`; liệt kê đủ commission; STATUS thành khối.
2. Group By Type.
   → Kỳ vọng: `?group=commissionType`; liệt kê đủ commission; TYPE thành khối.
3. Group By None → về danh sách thường.
   → Kỳ vọng: không còn `?group=`; liệt kê đủ commission.
**Kỳ vọng tổng:** nhóm chỉ sắp xếp lại, không lọc bớt.
**Ghi chú:** PASSED 2026-11-01 (TC 12060316) — 1 commission (ACCRUED, Referral): kiểm tra còn mỏng cho tới khi sổ có nhiều commission hơn.

#### PARTNER_UI_COMMISSIONS_017
**Mô tả test:** Partner Referral khiếu nại (dispute) commission của mình trên portal (⋮ → Dispute → lý do → Submit Dispute) → commission chuyển DISPUTED và dòng không còn menu ⋮. Là bản có submit của _015 (_015 không bao giờ submit).
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal`: 1 deal Referral đã Won CÓ SẴN của partner Referral cố định (cùng điều kiện với API _025; không có → BLOCKED). Commission được tạo riêng cho lần chạy này qua API (1 lần giả lập thanh toán 1,200 USD trên deal đó; rate 12 % → net $144). UI chạy bằng tài khoản portal của partner Referral (`make_referral_partner_page`); API SA chỉ dùng để tạo và đọc lại commission.
**Các bước:**
1. Trang Commissions có dòng đó: ACCRUED, đúng số tiền, có menu ⋮.
   → Expected: có dòng `C#<5 ký tự cuối của id>` (lật trang để tìm — danh sách không xếp mới nhất lên đầu); STATUS ACCRUED; AMOUNT = số tiền net; có menu ⋮.
2. ⋮ → Dispute mở 'Raise a Dispute', nút Submit bị khoá.
   → Expected: menu có Dispute; hộp thoại hiện đúng số tiền; Submit Dispute bị khoá khi lý do trống.
3. Nhập lý do rồi Submit Dispute → commission chuyển DISPUTED.
   → Expected: nhập lý do thì Submit Dispute mở khoá; submit xong API đọc ra `status=disputed` và `disputeReason` = lý do.
4. Tải lại trang: dòng hiện DISPUTED và không còn menu ⋮.
   → Expected: STATUS DISPUTED; không có menu ⋮.
**Teardown:** không — commission DISPUTED ở lại trên deal dùng chung.
**Expected (tổng):** partner dispute được commission của mình trên portal, 1 lần.
**Ghi chú:** PASSED 2026-11-06 (TC 12060317, run_20261106_152005). Bước 1 và 4 soft-collect. Danh sách không xếp mới nhất lên đầu: có 36 dòng thì commission mới nằm ở trang 2 (20 dòng/trang), nên tìm dòng bằng ô "Go to page".

### UI · DASHBOARD

#### PARTNER_UI_DASHBOARD_001
**Mô tả test:** Shell partner load được cho user channel-partner và mặc định vào Dashboard. Xác nhận shell chrome (brand + nav + profile), nav chỉ dành cho partner (không lộ route SA/tenant-only), và Dashboard load không có banner lỗi/authorization.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner; điều hướng về root portal `/` (Dashboard là trang mặc định) và chờ READY_MARKER "Tier & Performance".
**Các bước:**
1. Shell chrome partner render.
   → Expected: logo BlazeUp trên header (chữ "PARTNER PORTAL" bị bỏ ngày 2026-10-22), ≥5 link nav sidebar, và control "Open profile menu" hiển thị.
2. Chỉ nav partner được expose.
   → Expected: có route partner `/dashboard`, `/deals`, `/commissions`; KHÔNG có route SA/tenant-only (`/tenants`, `/billing`, `/plans`, `/partners`, `/connectors`, `/auditLog`).
3. Dashboard content load không banner lỗi/authorization.
   → Expected: không có "Something went wrong" / "not authorized" / "Unauthorized" / "403" / "Access denied"; panel "Tier & Performance" hiển thị trong `<main>`.
**Expected (tổng):** Shell partner load cho channel partner với Dashboard active, chỉ nav partner-scoped, không banner lỗi/auth.
**Ghi chú:** PASSED — verified 2026-07-28 (TC 12060401). Test shell kiểu access-control: chứng minh portal partner chỉ expose route partner và Dashboard là trang landing mặc định. Negative: N/A — assertion access-control đã nhúng sẵn (assert route SA-only vắng mặt). Idempotency: N/A — view read-only.
#### PARTNER_UI_DASHBOARD_002
**Mô tả test:** Mở Dashboard partner và xác nhận KPI metric card + các section panel render. Read-only: hoạt động với data rỗng (value có thể 0 / USD 0) — kiểm card render, không phụ thuộc con số cụ thể.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner; mở `/dashboard` qua shell và chờ READY_MARKER "Tier & Performance".
**Các bước:**
1. KPI card render, mỗi cái có metric value.
   → Expected: **Total pipeline ACV**, **Commission paid YTD**, **Active clients** đều hiển thị value (vd "USD 0" / 0).
2. Các section chính render.
   → Expected: **Tier & Performance**, **Territory Assignments**, **Action Required**, **Pipeline Snapshot** hiển thị.
**Expected (tổng):** Dashboard render KPI metric card + tất cả section chính (không phụ thuộc data).
**Ghi chú:** CẬP NHẬT 2026-10-26 — card thứ 3 theo nhãn LIVE "Active clients" (đổi từ "Active Tenants" trên build thấy ngày 2026-10-26; cùng quy tắc với card commission). CẬP NHẬT 2026-10-22 — card commission giờ theo nhãn LIVE "Commission paid YTD" (team quyết định; Figma ghi "Commission YTD"). Trước đó: FAILED — 2026-10-14 (TC 12060402): bước 1 dừng ở **Commission YTD** — build hiện tại ghi "Commission paid YTD". Dashboard đang được làm lại theo Figma đã thống nhất (node 10604-18631) và TC này kiểm theo NHÃN CỦA DESIGN, nên còn fail chừng nào build còn lệch; Total pipeline ACV và Active Tenants đã khớp. Trước đây PASSED — verified 2026-07-28. Content-test DASHBOARD đầu tiên — dựng nền page-object `DashboardPage` (KPI cards, sections). Data partner rỗng hiện "No Data Found" ở Action Required / Pipeline Snapshot. Negative: N/A — view read-only. Idempotency: N/A.
#### PARTNER_UI_DASHBOARD_003
**Mô tả test:** Component Tier Progress trên dashboard hiển thị tiến độ lên tier tiếp theo. Read-only.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner; mở `/dashboard` và chờ READY_MARKER "Tier & Performance".
**Các bước:**
1. Tier Progress hiển thị current tier + "working towards" next tier + current ARR.
   → Expected: "Tier Progress" có; **current tier** (REGISTERED/SELECT/ADVANCED/PREMIER), copy tier kế (**"\<số tiền\> more to \<next tier\>"**; build cũ: "Working towards \<next tier\>"), và **T12M ARR** hiển thị.
2. Progress metrics hiển thị.
   → Expected: **số deal** và **Win rate** hiển thị trong panel tier progress.
**Expected (tổng):** Tiến độ lên tier tiếp theo hiển thị (current tier + next-tier copy + ARR + metrics).
**Ghi chú:** PASSED 2026-10-22 (run_20261022_151618): current tier REGISTERED, "$49,998.80 USD more to SELECT", T12M ARR, 141 Deals, Win rate — panel Tier & Performance đã có lại; **đã đóng BUG-UI-014**. Trước đó: PASSED — verified 2026-07-28 (TC 12060403; current=SELECT, working towards ADVANCED, ARR USD 0). **Plan-vs-live:** plan còn liệt kê **threshold target**, **progress bar**, **remaining delta** — build này KHÔNG render (không có element `role=progressbar`, không có text threshold/remaining); chỉ hiển thị current tier + next-tier copy + ARR + deals/win-rate. Test assert đúng cái UI render. Negative: N/A — view read-only. Idempotency: N/A.
#### PARTNER_UI_DASHBOARD_004 — BLOCKED
**Intent:** Render — list Action Required CÓ pending tasks để partner thấy next actions (mỗi item có client/deal name, urgency/status, và action control).
**Lý do block:** Không có fixture / đường seed để list Action Required khác rỗng. Partner test (channel-partner) data rỗng — section render empty-state graceful ("Action Required · No Data Found · Looks like there's nothing here yet"). Item Action-Required là DERIVED (renewal đến hạn, deal cần partner xử lý); không có API partner-side để seed, và các deal QA-AUTO đang có (chờ SA duyệt) không surface vào đây. Positive "has pending tasks" chưa verify được cho tới khi có partner account có action item thật (hoặc seed hook). Xem lại khi có partner data đầy đủ.
**Verify lại 2026-10-23:** partner dùng chung vẫn "You're all caught up" (dù có deal pending, tenant won, deal approved) — chưa có spec sự kiện nào sinh task; BLOCKED tới khi có.
#### PARTNER_UI_DASHBOARD_005 — FAILED (by design · BE gap)
**Mô tả test:** Tier-qualification math trên dashboard — theo PRD §2.1/§4.3, component Tier Progress phải hiển thị **T12M ARR threshold target** của tier kế, **remaining delta** để đạt, và **progress bar**, bên cạnh current tier + ARR.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner; mở `/dashboard` và chờ READY_MARKER "Tier & Performance"; định vị component Tier Progress.
**Các bước:**
1. Current tier + current T12M ARR hiển thị (baseline).
   → Expected: current tier (REGISTERED/SELECT/ADVANCED/PREMIER) + "T12M ARR" hiển thị.
2. Next-tier T12M ARR threshold target + remaining delta hiển thị.
   → Expected: có figure threshold/target/remaining hướng tới tier kế (vd "$49,998.80 USD more to SELECT").
3. Progress bar hướng tới threshold hiển thị.
   → Expected: có element `role=progressbar` / `<progress>`.
**Expected (tổng):** Threshold + remaining delta + progress bar của tier-qualification hiển thị.
**Ghi chú:** PASSED 2026-10-22 (run_20261022_151618): panel hiện khoảng còn thiếu ("$49,998.80 USD more to SELECT") và một `role=progressbar` nhãn "Tier Progress" — **đã đóng BUG-UI-007**, bỏ marker `be_gap`. Số ngưỡng (threshold) chưa được in ra; bước 2 chấp nhận threshold HOẶC delta. Trước đó: FAILED by design (`be_gap`, loại khỏi merge gate; **BUG-UI-007**) — verified 2026-07-28 (TC 12060405). Build hiện chỉ render current tier, copy "Working towards \<next tier\>", current ARR (USD 0), và deal/win-rate ("0/0 deals") — KHÔNG render bất kỳ ARR threshold, remaining-delta, hay progress bar (không có `role=progressbar`). Assertion fail với "confirm with BE". Bổ trợ cho DASHBOARD_003 (chỉ assert cái UI *có* render); TC này ghim phần tier-qualification math còn thiếu như một gap được track. Loại khỏi merge gate (`be_gap`). Negative: N/A — view calc read-only. Idempotency: N/A.
#### PARTNER_UI_DASHBOARD_006 — BLOCKED (cần fixture trạng thái downgrade)
**Intent:** Cảnh báo **tier downgrade pending** — dashboard hiện notice 30 ngày + thông tin grace-quarter (PRD §2.1/§5.5).
**Lý do block:** Partner test không ở trạng thái **tier-downgrade-pending**, và không có đường seed (downgrade suy ra từ T12M ARR tụt dưới threshold của tier hiện tại qua 1 grace quarter). Không có partner ở trạng thái đó → không trigger/verify được notice 30 ngày + grace quarter. Cũng phụ thuộc tier-qualification math mà _005 đã cho thấy UI chưa render đủ. Unblock với partner fixture ở trạng thái downgrade-pending (+ UI cảnh báo).
#### PARTNER_UI_DASHBOARD_007 — FAILED
**Mô tả test:** (Negative guard) Dashboard ẩn vanity metrics — theo PRD §4.3, view dashboard đầu tiên chỉ hiển thị giá trị actionable/decision-supporting (pipeline ACV, commission, active tenants, tier progress, action items, pipeline snapshot) và KHÔNG surface vanity metric (page/profile views, impressions, followers, bounce rate, login count, …).
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner; mở `/dashboard` và chờ READY_MARKER "Pipeline Snapshot".
**Các bước:**
1. Chỉ KPI metric actionable/decision-supporting hiển thị.
   → Expected: Total pipeline ACV, Commission paid YTD, Active clients hiển thị.
2. Không có vanity metric non-actionable.
   → Expected: không có {page views, profile views, impressions, followers, bounce rate, time on page, click-through, logins, vanity} trong `<main>`.
3. Hierarchy trang vẫn highlight các section actionable.
   → Expected: Action Required, Tier Progress, Pipeline Snapshot hiển thị.
**Expected (tổng):** Dashboard chỉ surface metric actionable + hierarchy action/tier/pipeline; vanity metric bị ẩn.
**Ghi chú:** CẬP NHẬT 2026-10-22 — bước 1 dùng nhãn live "Commission paid YTD" (team quyết định); bước 3 pass lại vì Tier Progress đã có lại (đóng BUG-UI-014 ngày 2026-10-22). Trước đó: FAILED — 2026-10-14 (TC 12060407): bước 1 dừng ở **Commission YTD** (build ghi "Commission paid YTD"), và bước 3 cũng sẽ fail ở **Tier Progress**, thứ build không còn render (BUG-UI-014). Cả hai đều là chỗ build lệch Figma đã thống nhất. Trước đây PASSED — TC 12060407, verified 2026-07-30 (chạy xanh khi staging hồi; "pending verify" trước đó là do staging MFE outage tạm thời 2026-07-28, không phải lỗi test). Negative TC by design (guard vắng mặt vanity metric); đây chính là negative counterpart. Idempotency: N/A — view read-only.
#### PARTNER_UI_DASHBOARD_008 — BLOCKED (feature Blazey AI)
**Intent:** Hỏi Blazey (widget trên dashboard) câu **status deal** → trả lời gồm stage hiện tại, next action, contact của BlazeUp rep; scope đúng deal của partner đang login.
**Lý do block:** Phụ thuộc **Blazey AI assistant** (feature AI defer) — widget chưa có/không test được trên build hiện tại — + cần deal data thật. Unblock khi Blazey ra + partner có deal.
#### PARTNER_UI_DASHBOARD_009 — BLOCKED (feature Blazey AI)
**Intent:** Hỏi Blazey câu **tier projection** ("cần thêm bao nhiêu ARR để lên Premier?") → trả lời gồm current tier, T12M ARR, ARR gap tới tier kế, và timeline ước tính; số khớp tier progress bar.
**Lý do block:** Giống _008 — phụ thuộc Blazey AI (defer) + tier data. Lưu ý các số tier-qualification (threshold/gap) nó cần cũng chính là phần _005 cho thấy UI chưa render đủ. Unblock khi Blazey ra.
#### PARTNER_UI_DASHBOARD_010
**Mô tả:** Số đếm trên Pipeline Snapshot của dashboard bằng các tab trạng thái ở Deals, và "Show all (N)" của mỗi cột mở Deals đúng trạng thái đó (`/deals?status=registered|approved|won`) với đúng N deal cùng trạng thái.
**Setup (điều kiện):** Channel partner; đọc các tab ở Deals trước làm mốc, rồi mở /dashboard.
**Các bước:**
1. Số đếm mỗi cột snapshot bằng tab tương ứng ở Deals.
   → Kỳ vọng: PENDING / APPROVED / IN PROGRESS / WON = Pending / Approved / In Progress / Won (N).
2. Mỗi 'Show all (N)' mở Deals đúng trạng thái với N deal.
   → Kỳ vọng: với từng nút — `?status=<trạng thái API>`, tab đó được chọn, liệt kê N deal, mọi dòng đúng trạng thái.
**Kỳ vọng tổng:** snapshot và các link của nó khớp với Deals.
**Ghi chú:** PASSED 2026-11-01 (TC 12060410) — Pending 140, Approved 6, In Progress 0 (không có nút), Won 20. Link mở lại /deals từ đầu: TC chờ tới khi danh sách hiện đúng trạng thái.
#### PARTNER_UI_DASHBOARD_011
**Mô tả:** Dòng "Closed: Rejected n Lost n Expired n" dưới snapshot bằng các tab ở Deals, và mỗi số mở Deals đúng trạng thái (`/deals?status=rejected|lost|expired`) với các deal của nó.
**Setup (điều kiện):** Channel partner; đọc các tab ở Deals trước, rồi mở /dashboard.
**Các bước:**
1. Rejected / Lost / Expired bằng tab tương ứng ở Deals.
   → Kỳ vọng: mỗi số = (N) của tab.
2. Mỗi số mở Deals đúng trạng thái với các deal của nó.
   → Kỳ vọng: `?status=`, tab đó được chọn, liệt kê N deal, mọi dòng đúng trạng thái (Expired 0 → danh sách trống).
**Kỳ vọng tổng:** các số Closed khớp Deals và dẫn tới đúng danh sách.
**Ghi chú:** PASSED 27/11/2026 (run_20261127_173109) sau khi sửa automation: stage trống (Expired 0) làm bước chờ danh sách xong ngay khi các tab chưa hiện, nên ngày 26/11 "selected tab" đọc ra ''; giờ chờ tới khi tab được chọn (`wait_selected_stage`). Trước đó: PASSED 2026-11-01 (TC 12060411) — Rejected 5, Lost 6, Expired 0.
#### PARTNER_UI_DASHBOARD_012
**Mô tả:** Card Territory Assignments trên dashboard hiện đúng `GET …/partner/portal/territories` trả về, và "View detail" mở Resources, nơi liệt kê cùng các territory.
**Setup (điều kiện):** Channel partner mở /dashboard; ghi lại response territories.
**Các bước:**
1. Card Territory hiện đúng những gì …/territories trả về.
   → Kỳ vọng: "No territories assigned" khi API không có territory nào, ngược lại liệt kê đủ.
2. 'View detail' mở Resources, nơi nói giống vậy.
   → Kỳ vọng: /resources; số territory ở đó bằng nhau.
**Kỳ vọng tổng:** card và Resources khớp với API.
**Ghi chú:** PASSED 2026-11-01 (TC 12060412) — không có territory ("You're open to operate globally…").
#### PARTNER_UI_DASHBOARD_013
**Mô tả:** Nút "Register a deal" trên dashboard (đầu Pipeline Snapshot) mở wizard đăng ký deal.
**Setup (điều kiện):** Channel partner ở /dashboard.
**Các bước:**
1. 'Register a deal' → wizard mở ở bước 1.
   → Kỳ vọng: wizard Register-a-Deal, "Step 1 of 3".
**Kỳ vọng tổng:** nút trên dashboard bắt đầu đăng ký chỉ với một cú bấm.
**Ghi chú:** FAILED 2026-11-01 (TC 12060413, **BUG-UI-042**): nút chỉ chuyển sang /deals — sau 10 giây (6 giây lúc probe) không có wizard; partner phải bấm "Register a deal" thêm lần nữa ở đó.
### UI · MY_CLIENTS

**Đã deploy — re-scope 2026-10-23.** `/clients` ("My Clients") đã có trên portal: 4 thẻ đếm (Active / Total / Suspended / Churned), thanh Group By + Filter + tìm kiếm, bảng 8 cột (CLIENT, DOMAIN, ARR AT SIGNING, BILLING, SOURCE, CLIENT SINCE, STATUS, ACTIONS) và trang chi tiết `/clients/<tenant id>` (tab Overview / Usage / Commission history). Build này chưa có mục sidebar — vào bằng URL. Client của partner dùng chung đến từ các deal won (TC E2E deal-lifecycle thêm 1 client mỗi run). File: `tests/blazeup/ui/partner/my_clients/test_my_clients.py` · page object `pages/blazeup/partner/clients_page.py`.

#### PARTNER_UI_MY_CLIENTS_002
**Mô tả:** My Clients liệt kê client sau khi close của partner; thẻ đếm, bảng và phân trang khớp nhau.
**Setup (điều kiện):** Partner dùng chung (PARTNER_CHANNEL_EMAIL) có ít nhất 1 client; mở `/clients`. Không có client → BLOCKED.
**Các bước:**
1. Trang hiện 4 thẻ đếm và bảng client.
   → Kỳ vọng: Active clients / Total clients / Suspended / Churned đều có số; các cột là CLIENT, DOMAIN, ARR AT SIGNING, BILLING, SOURCE, CLIENT SINCE, STATUS, ACTIONS.
2. Mọi client đều có dòng và trạng thái hợp lệ.
   → Kỳ vọng: số dòng = "Total clients" = tổng phân trang ("Showing 1 - n of N"); mọi STATUS là ACTIVE / SUSPENDED / CHURNED; CLIENT SINCE và ARR AT SIGNING có giá trị ở mọi dòng.
3. Thẻ Active bằng số dòng ACTIVE.
   → Kỳ vọng: "Active clients" = số dòng ACTIVE.
**Kỳ vọng tổng:** danh sách hiện đủ client sau close, khớp với thẻ đếm.
**Ghi chú:** PASSED 2026-10-23 (5 client). Chỉ đọc. Negative: N/A — chỉ đọc, không có input. Quan sát, cần confirm: cột CLIENT và DOMAIN in mã tenant (`000388`) thay vì tên công ty / domain.

#### PARTNER_UI_MY_CLIENTS_003
**Mô tả:** Trang chi tiết client hiện ARR, renewal, usage, support ticket và CSM (PRD §1.3, §4.6).
**Setup (điều kiện):** Mở My Clients và trang chi tiết của client đầu tiên (`/clients/<tenant id>`).
**Các bước:**
1. Trang chi tiết mở đúng client, có đủ tab.
   → Kỳ vọng: có mã tenant trên trang; tab Overview, Usage, Commission history.
2. Có ARR.
   → Kỳ vọng: ô "ARR at signing" có số tiền.
3. Health score và Support tickets load được.
   → Kỳ vọng: không section nào báo "Couldn't load this section".
4. Có ngày renewal và CSM.
   → Kỳ vọng: Overview có ngày renewal và người CSM / Customer Success.
5. Tab Usage hiện usage của client.
   → Kỳ vọng: có dữ liệu usage, không phải dòng "Usage isn't available yet".
**Kỳ vọng tổng:** thẻ client có đủ các mục PRD §4.6 liệt kê.
**Ghi chú:** 26/11/2026 (client 000455): bước 3 cũng fail — Health score và Support tickets báo "Couldn't load this section" (**BUG-UI-059**, ALSO FAILS); bước 4 như cũ (BUG-UI-023 / 024). Trước đó: FAILED 2026-10-23 (client `000388`): bước 1–3 pass; bước 4 — không có ngày renewal (**BUG-UI-023**) và CSM (**BUG-UI-024**); bước 5 — "Usage isn't available yet" (**BUG-UI-025**). Soft-collect, mọi gap báo trong 1 run. Cần confirm với team: bug hay chưa làm. Ở client cũ (`000204`, probe 2026-10-23) Health score và Support tickets đều báo "Couldn't load this section"; ở `000388` thì load được.

#### PARTNER_UI_MY_CLIENTS_008
**Mô tả:** Filter → Quick Filter → Status (Active / Suspended / Churned) chỉ giữ client đúng status đó, đúng bằng số trên thẻ đếm tương ứng.
**Setup (điều kiện):** Mở My Clients; đọc các thẻ đếm Active clients / Suspended / Churned.
**Các bước:**
1. Quick Filter → Status: Active.
   → Kỳ vọng: mọi dòng còn lại có STATUS là ACTIVE; số client hiển thị ("Showing … of N") = thẻ Active clients.
2. Mở lại trang, Quick Filter → Status: Suspended.
   → Kỳ vọng: mọi dòng còn lại là SUSPENDED; số client = thẻ Suspended (không còn dòng nào khi thẻ là 0).
3. Mở lại trang, Quick Filter → Status: Churned.
   → Kỳ vọng: mọi dòng còn lại là CHURNED; số client = thẻ Churned (không còn dòng nào khi thẻ là 0).
**Kỳ vọng tổng:** quick filter status thu hẹp danh sách về đúng các client có status đó.
**Ghi chú:** PASSED 2026-10-26 (TC 12060808; partner dùng chung: 10 Active / 0 Suspended / 0 Churned). Mỗi status bắt đầu từ trang mở lại để filter không cộng dồn. Các option là chip `role=tab` trong popover Filter — tìm theo chữ trên toàn trang từng bấm nhầm vào badge STATUS / thẻ đếm. Đổi phạm vi 2026-10-26 từ "Health: At risk": Quick Filter không còn Health và bảng không có cột health, nên bug của bước đó (BUG-UI-026) đã close vì không còn áp dụng.

#### PARTNER_UI_MY_CLIENTS_009
**Mô tả:** Tìm client theo tên chỉ giữ client khớp; tên không khớp thì không còn dòng nào.
**Setup (điều kiện):** Mở My Clients; tên tìm là tên mà cột CLIENT đang in (thứ người dùng sẽ gõ).
**Các bước:**
1. Tìm tên của client đó.
   → Kỳ vọng: chỉ còn client đó.
2. Tìm một tên không khớp gì.
   → Kỳ vọng: không còn dòng client nào.
**Kỳ vọng tổng:** tìm được client theo tên mà danh sách hiển thị.
**Ghi chú:** FAILED 2026-10-23 ở bước 1: tìm `000204` không ra gì — "No matching clients · Client names aren't available yet, so search may not find them." Chính trang tự nêu gap (client chưa có tên; danh sách in mã tenant) — **BUG-UI-027**. Bước 2 (negative) pass.

- PARTNER_UI_MY_CLIENTS_001 — BLOCKED (CTA renewal ở Action Required: Action Required trên dashboard không có task renewal — "You're all caught up"; verify 2026-10-23)
- PARTNER_UI_MY_CLIENTS_004 — BLOCKED (đăng ký renewal từ trang chi tiết: không có nút renewal / đăng ký; verify 2026-10-23)
- PARTNER_UI_MY_CLIENTS_005 — BLOCKED (thêm client MSP: My Clients không có nút thêm client; verify 2026-10-23)
- PARTNER_UI_MY_CLIENTS_006 — BLOCKED (Security: consent ticket MSP mặc định OFF: trang không có tuỳ chọn consent MSP; verify 2026-10-23)
- PARTNER_UI_MY_CLIENTS_007 — BLOCKED (filter "Renewal This Quarter": quick filter chỉ có Status + Health, More options = Billing / Source; verify 2026-10-23)
- PARTNER_UI_MY_CLIENTS_010 — BLOCKED (Blazey client insight: không có trên trang chi tiết; Blazey AI hoãn)
- PARTNER_UI_MY_CLIENTS_011 — BLOCKED (đăng ký expansion deal từ My Clients: không có nút expansion ở danh sách lẫn chi tiết; verify 2026-10-23)
- PARTNER_UI_MY_CLIENTS_012 — BLOCKED (expansion dùng lại tenant: phụ thuộc _011)
- PARTNER_UI_MY_CLIENTS_013 — BLOCKED (ARR sau khi close expansion: phụ thuộc _011)
- Quan sát 2026-10-23, không phải TC: nút ⋮ "Client actions" ở mỗi dòng không mở menu nào.
#### PARTNER_UI_MY_CLIENTS_014
**Mô tả:** Group By Source và "More Options" của Filter (Source, Billing) lọc My Clients đúng, so với `GET …/partner/portal/clients` trang tải. Group By xếp các giá trị giống nhau liền nhau (không có tiêu đề nhóm) và giữ trên URL (`?group=`); More Options là multi-select, ghi lên URL (`?source=partner_referral`…) và nút đổi thành "N Filter".
**Setup (điều kiện):** Channel partner mở /clients; ghi lại response clients (BLOCKED khi partner chưa có client).
**Các bước:**
1. Group By Source → vẫn đủ client, mỗi source thành một khối.
   → Kỳ vọng: có `?group=`; vẫn liệt kê mọi client; các giá trị SOURCE giống nhau nằm liền nhau.
2. Reload vẫn giữ cách nhóm.
   → Kỳ vọng: SOURCE vẫn thành khối.
3. More Options · Source = Referral → chỉ còn client Referral.
   → Kỳ vọng: số dòng = số client API có source referral, tất cả "Referral"; nút "1 Filter".
4. + Co-sell, + Billing = Direct → hợp của 2 source, vẫn chỉ Direct.
   → Kỳ vọng: số dòng = số client API có source Referral hoặc Co-sell VÀ billing Direct; SOURCE ∈ {Referral, Co-sell}; BILLING = Direct.
5. Xoá cả 2 bộ lọc → mọi client trở lại.
   → Kỳ vọng: liệt kê đủ client; nút "Filter".
**Kỳ vọng tổng:** nhóm và bộ lọc thêm hiện đúng những client chúng mô tả.
**Ghi chú:** PASSED 2026-10-30 (TC 12060814) — 12 client (Reseller / Referral 3 / Co-sell 1, đều Direct). Sau khi chọn giá trị, popover Filter có thể vẫn mở — bấm Filter khi popover đang mở sẽ đóng nó, nên page object bấm Escape tới khi không còn popover nào.
#### PARTNER_UI_MY_CLIENTS_015
**Mô tả:** Sắp xếp cột ở My Clients: CLIENT / ARR AT SIGNING / CLIENT SINCE sắp tăng rồi giảm (ở server, `?sort=client|arrCents|attachedAt:<dir>`, `aria-sort` trên header), bấm lần 3 về thứ tự mặc định (client mới nhất trước). CLIENT được kỳ vọng theo bảng chữ cái, không phân biệt hoa thường (như trang Team).
**Setup (điều kiện):** Channel partner ở /clients (BLOCKED khi chưa có client); đọc thứ tự mặc định trước.
**Các bước:**
1. CLIENT: tăng dần, rồi giảm dần.
   → Kỳ vọng: `?sort=client:asc|desc`; aria-sort; tên theo bảng chữ cái, bỏ qua hoa thường.
2. ARR AT SIGNING: tăng dần, rồi giảm dần.
   → Kỳ vọng: `?sort=arrCents:asc|desc`; số tiền đúng thứ tự.
3. CLIENT SINCE: tăng dần, rồi giảm dần.
   → Kỳ vọng: `?sort=attachedAt:asc|desc`; ngày đúng thứ tự.
4. Bấm lần 3 về thứ tự mặc định.
   → Kỳ vọng: không còn `?sort=`; đúng thứ tự đọc lúc setup.
**Kỳ vọng tổng:** mọi cột sắp xếp được đều xếp danh sách theo cách người đọc hiểu.
**Ghi chú:** FAILED 2026-11-01 (TC 12060815), chỉ ở bước 1: CLIENT sắp xếp PHÂN BIỆT HOA THƯỜNG — tăng dần "Dell3", "Phat Dat Computer …", rồi mới "nhacvui"; giảm dần "nhacvui" đứng đầu (request `GET …/portal/clients?sort=clientTenantName:asc|desc`) — cùng lỗi với BUG-UI-043 ở Deals. Bước 2–4 PASS. ARR sắp xếp theo con số hiển thị trong đơn vị tiền của nó, không quy đổi: ₫4,800,000 (≈ $186) đứng đầu khi giảm dần và ₹1,200 nằm giữa các dòng $1,200 — chỉ ghi nhận, không assert.
#### PARTNER_UI_MY_CLIENTS_016
**Mô tả:** Mọi tab ở trang chi tiết client đều mở được, được chọn và hiện các phần của nó mà không lỗi tải: Overview, Usage, Company profile (thêm ngày 2026-11-01) và Commission history; "Created" ở Company profile bằng CLIENT SINCE ở danh sách.
**Setup (điều kiện):** Channel partner mở chi tiết client đầu tiên từ /clients (BLOCKED khi chưa có client).
**Các bước:**
1. Overview: được chọn, hiện đủ phần, không lỗi.
   → Kỳ vọng: Client information, Health score, ARR at signing, Commission terms, Support tickets; không có "Couldn't load this section".
2. Usage: được chọn, hiện đủ phần, không lỗi.
   → Kỳ vọng: AI spend, Daily tokens, Agent usage, Top keywords.
3. Company profile: được chọn, hiện đủ phần, không lỗi.
   → Kỳ vọng: Company & legal, Billing & subscription, Legal entities; Created = CLIENT SINCE.
4. Commission history: được chọn, hiện đủ phần, không lỗi.
   → Kỳ vọng: DATE / TYPE / STATUS / NET AMOUNT (hoặc trạng thái trống).
**Kỳ vọng tổng:** toàn bộ hồ sơ client truy cập được và tải được.
**Ghi chú:** FAILED 26/11/2026 (run_20261126_124652, client 000455; client 000454 cũng vậy) — **BUG-UI-059**: Overview (Health score, Support tickets), Usage và Company profile báo "Couldn't load this section"; API clients của portal trả health / tickets / tenant {available: false, reason: UNAVAILABLE}. PASSED 03/11/2026. Trước đó: PASSED 2026-11-01 (TC 12060816), client 000417. Ghi nhận, không assert: Company profile → Billing & subscription hiện Plan "—", Status TRIAL và Seats 1 / 0 cho tenant được Won trên plan "Enterprise Test New (v3)" với 2 seat.

### UI · MY_PIPELINE

#### PARTNER_UI_MY_PIPELINE_001
**Mô tả test:** Wizard Register-a-Deal, bước 1: nhập company details hợp lệ → wizard sang bước tiếp theo và giữ nguyên dữ liệu đã nhập. Chỉ thao tác modal (mở → điền → advance → back); không submit nên không tạo deal.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner; mở `/deals`; click "Register a deal" mở wizard (mở ở "Step 1 of 3 — Register company").
**Các bước:**
1. Nhập company details (name, domain, country) + primary contact (name, email), rồi verify mỗi field giữ đúng giá trị đã nhập.
   → Expected: mỗi field **echo** đúng giá trị nhập (company name, domain, contact name, email — không bị mutate/clear), country đã chọn, và — khi đủ required — "Next" **enabled**. ("Hợp lệ" ở đây = đủ required + field echo đúng; build này không format-check field — gap đó là _003.)
2. Click Next.
   → Expected: wizard sang **Step 2 of 3 (Deal info)** và nội dung Deal-info render (field chỉ có ở step 2, vd "Expected close date", hiển thị — chứng minh đã sang đúng Deal info, không chỉ đổi counter). Kiểm sâu các field Deal-info là _008–_012.
3. Back về bước 1.
   → Expected: về Step 1 of 3 và **company name được giữ nguyên**.
**Expected (tổng):** Bước 1 hợp lệ đưa wizard tiến tới và dữ liệu được giữ qua các bước.
**Ghi chú:** PASSED — verified 2026-07-24 (TC 12060201). **Plan-vs-live:** plan ghi "advances to the contact step", nhưng wizard thật đặt primary contact NGAY trong bước 1 ("Register company"); bước 1 hợp lệ → sang bước 2 ("Deal info"). Validation bằng cách **disable "Next"** cho tới khi đủ required (build này không có inline error text). Không dính bug deals-list (_024/_025) — wizard là modal độc lập. Negative counterpart: **_002**. Idempotency: N/A — điều hướng modal, không submit/tạo.

#### PARTNER_UI_MY_PIPELINE_002
**Mô tả test:** Đối trọng negative của _001: để trống required **company name** → wizard bị chặn tiến bước; điền vào thì bỏ chặn — chứng minh company name là required.
**Chuẩn bị (điều kiện tiên quyết):** Mở `/deals`; mở wizard Register-a-Deal (Step 1 of 3).
**Các bước:**
1. Điền mọi field required KHÁC (domain, country, contact name, email) và CHỈ để trống company name.
   → Expected: xác nhận company field trống trong khi các field khác giữ giá trị; "Next" giữ **disabled** và wizard vẫn ở Step 1 of 3 — nên việc bị chặn quy **chỉ** do thiếu company name.
2. Điền company name.
   → Expected: "Next" thành **enabled** (company name là field required đang chặn).
**Expected (tổng):** Thiếu required (company name) chặn advance; điền vào cho phép advance.
**Ghi chú:** PASSED — verified 2026-07-24 (TC 12060202). **Plan-vs-live:** plan ghi "required field error is shown", nhưng build này KHÔNG có inline error text — nó enforce required bằng cách **disable "Next"**, nên test assert chuyển đổi disabled→enabled thay vì error message. Idempotency: N/A (validation negative, không submit).
#### PARTNER_UI_MY_PIPELINE_003
**Mô tả test:** Negative: domain vi phạm rule của field Domain (chỉ chữ, số, dấu gạch ngang — không dấu chấm/ký tự đặc biệt, vd `my-company`) phải bị từ chối với format error (chặn advance hoặc flag field). Tất cả case đều chạy (thu thập).
**Chuẩn bị (điều kiện tiên quyết):** Mở wizard Register-a-Deal (bước 1) với company name, country, primary contact hợp lệ; chỉ thay đổi field Domain.
**Các bước:** (mỗi case = nhập domain malformed, blur, kiểm tra bị từ chối)
1. `@@@` (ký tự đặc biệt) → Expected: bị từ chối (Next disabled hoặc field flagged, inline "Use letters, numbers, and hyphens only — no dots or symbols").
2. `ab cd` (có space) → Expected: bị từ chối.
3. `acme.com` (có dấu chấm) → Expected: bị từ chối.
4. `http://x.com` (scheme + dấu chấm + ký tự đặc biệt) → Expected: bị từ chối.
**Expected (tổng):** Domain malformed bị từ chối với format error rõ ràng; không tạo deal.
**Ghi chú:** PASSED — verified 2026-09-30 (TC 12060203). FE đã validate field Domain (BUG-UI-003 đã fix). Bộ input sửa ngày 2026-09-30: bỏ `notadomain` — đây là subdomain label HỢP LỆ theo rule (không chấm/ký tự đặc biệt), để nó trong list invalid làm TC fail sai; thay bằng `acme.com` (có dấu chấm). Positive sibling: _001. Idempotency: N/A (không submit).
#### PARTNER_UI_MY_PIPELINE_004
**Mô tả test:** Trong register wizard, nhập domain (subdomain label) đã bị reserve bởi 1 deal active khác → hiện inline warning active-account/conflict; domain free → không warning. Chỉ UI (không submit).
**Chuẩn bị (điều kiện tiên quyết):** Chứng minh qua API partner `check-domain` label ứng viên nào reserved (`available=false`) vs free (`available=true`) — để assertion UI không vòng vo. Mở wizard với company/country/contact hợp lệ. LƯU Ý: field "Domain" là **subdomain label** (lowercase/số/gạch nối, KHÔNG dấu chấm) — placeholder "acme.com" gây nhầm; giá trị có dấu chấm → check-domain trả 400.
**Các bước:**
1. Nhập domain RESERVED (đã chứng minh `available=false`, vd "test").
   → Expected: hiện inline warning, vd **"This domain is already taken. Please try a different one."** (câu mới từ thay đổi check-domain ngày 2026-10-05, cho domain đã có tenant; domain đang bị deal active khác giữ thì vẫn là câu cũ "reserved by another active deal … conflict queue") (Next vẫn enabled — deal sẽ vào conflict queue khi submit, không bị chặn.)
2. Nhập domain AVAILABLE (đã chứng minh `available=true`) — control.
   → Expected: không có warning reserved/active-deal.
**Expected (tổng):** Domain reserved hiện inline warning active-account/conflict; domain free thì không.
**Ghi chú:** PASSED — verify lại 2026-10-14 (TC 12060204) sau khi câu cảnh báo đổi thành "already taken"; fail ngày 13–14/10 chỉ vì test còn khớp câu cũ. Verify lần đầu 2026-07-27. Khi blur, field gọi `GET /v1/partner/portal/check-domain?domain=<label>`; `available=false` (reason vd `deal_won`) trigger warning inline. Trạng thái reserved/free được chứng minh qua API trước (không vòng vo). Nếu không có label reserved nào trong danh sách ứng viên, test SKIP với lý do rõ (không false-pass). Kết quả submit → conflict-queue là _005. Negative/control: nhánh domain available (không warning) đã bao gồm. Idempotency: N/A (read-only check).
#### PARTNER_UI_MY_PIPELINE_005
**Mô tả test:** Submit toàn bộ register wizard với domain đang bị deal active của partner khác giữ (nhánh conflict). PRD §4.4: wizard cảnh báo khi rời ô domain nhưng partner vẫn submit được, và deal vào conflict queue.
**Chuẩn bị (điều kiện tiên quyết):** Seed 1 partner active và đăng ký cho nó 1 deal qua API SA trên 1 domain mới (deal này giữ domain). Mở wizard bằng partner dùng chung; điền bước 1 (company, domain đang bị giữ, country, contact).
   → Expected: hiện inline warning "reserved by another active deal … conflict queue".
**Các bước:**
1. Warning không chặn: sang Deal info.
   → Expected: "Next" enabled với domain đang bị giữ; wizard tới Step 2 of 3.
2. Điền Deal info — plan (billing cycle tự set), granted seats, expected close date (tháng sau) → sang Summary.
   → Expected: Deal info đủ → "Next" enabled; wizard tới Step 3 of 3 (Summary).
3. Tick "I confirm this deal is in <currency>" (bắt buộc từ 2026-10; "Submit Deal" bị khoá cho tới khi tick), rồi bấm "Submit Deal".
   → Expected: submit thành công — `POST /v1/partner/portal/deals` trả **201** + deal id.
**Teardown:** reject cả 2 deal (deal giữ domain và deal wizard vừa tạo) qua API SA; partner seed được fixture xoá.
**Expected (tổng):** Với domain đang bị deal của partner khác giữ, wizard cảnh báo, vẫn submit được, và deal được tạo.
**Ghi chú:** **be_gap — BUG-UI-034 (Open, 2026-10-26)**, nằm ngoài merge gate: `GET /v1/partner/portal/check-domain` trả `available: true` cho domain đang bị deal Registered hoặc Approved của partner khác giữ, nên không có warning (bước Chuẩn bị fail). Conflict vẫn được phát hiện sau khi submit (SA Deals gắn "You resolve this conflict" cho cả 2 deal). Viết lại 2026-10-26: trước đây TC lấy label "taken" đầu tiên trong danh sách cố định ("test"); từ thay đổi check-domain 2026-10-05, label đó đã tồn tại thành tenant/DNS, báo "This domain is already taken" và KHOÁ Next (run_20261026_151133) — là quy tắc khác, không phải nhánh conflict. Việc khoá đó có đúng ý không (PRD §4.4 nói domain đã là tenant vẫn submit được) là câu hỏi mở cho PO. Lịch sử: PASSED 2026-10-14 (201); lần PASS giả 2026-10-14 đã được loại bằng cách bắt lệnh POST. Phát hiện conflict còn được cover ở API `2060204`. Idempotency: N/A ở đây (duplicate-register là _022).
#### PARTNER_UI_MY_PIPELINE_006
**Mô tả test:** Negative (required): để trống **email** primary-contact → chặn wizard advance; điền email hợp lệ → bỏ chặn — chứng minh email là required.
**Chuẩn bị (điều kiện tiên quyết):** Mở wizard (Step 1); điền mọi field required khác (company name, domain, country, contact name).
**Các bước:**
1. Để trống contact email (các field khác đã điền).
   → Expected: xác nhận email trống trong khi field khác giữ giá trị; "Next" giữ **disabled** — chặn quy chỉ do thiếu email.
2. Điền email hợp lệ.
   → Expected: "Next" thành **enabled**.
**Expected (tổng):** Email required trống chặn advance; email hợp lệ cho advance.
**Ghi chú:** PASSED — verified 2026-07-27 (TC 12060206). Cùng cơ chế _002: required enforce bằng disable "Next" (không inline error). Idempotency: N/A (validation, không submit).

#### PARTNER_UI_MY_PIPELINE_007
**Mô tả test:** Negative (fail-by-design): **email** contact malformed phải bị từ chối với format error (chặn advance hoặc flag field). Tất cả case đều chạy (thu thập).
**Chuẩn bị (điều kiện tiên quyết):** Mở wizard (Step 1) với company/domain/country/contact-name hợp lệ; chỉ thay đổi email.
**Các bước:** (mỗi case = nhập email malformed, blur, kiểm bị từ chối)
1. `notanemail` (không @) → Expected: bị từ chối. **Hiện FAIL** — được chấp nhận (field giữ giá trị, Next enabled, không flag).
2. `abc@` (không domain) → Expected: bị từ chối. **Hiện FAIL** — được chấp nhận.
3. `abc@x` (không TLD) → Expected: bị từ chối. **Hiện FAIL** — được chấp nhận.
4. `a b@x.com` (có space) → Expected: bị từ chối. **Hiện FAIL** — được chấp nhận.
**Expected (tổng):** Email malformed bị từ chối với format error rõ ràng; không tạo deal.
**Ghi chú:** PASSED — verify lại 2026-08-10 (TC 12060207); trước đây FAILED có chủ đích (`be_gap`, **BUG-UI-004**, nay đã Closed). FE đã bổ sung validation, nên marker `be_gap` được gỡ và TC này quay lại trong merge gate. Gap gốc, giữ lại để tra cứu: Register wizard **không validate email format**: mọi email malformed (kể cả `notanemail` / `a b@x.com` có space) đều được chấp nhận — field giữ giá trị, "Next" vẫn enabled, field không bao giờ bị flag (`aria-invalid` không set). Cùng loại gap với _003 (domain). **Confirm với FE** — thêm validate email-format ở field contact email. Positive sibling: _001. Idempotency: N/A (không submit).
#### PARTNER_UI_MY_PIPELINE_008
**Mô tả test:** Deal type đi theo loại partner (requirement 2.2) và được giữ nguyên tới Summary. Deal type mong đợi được tra cho partner đang đăng nhập trong `utils/partner_rules.py` — không viết cứng: Channel (= Reseller/VAR) → **Reseller**, Referral → **Referral**; SI và MSP chưa được requirement định nghĩa nên TC báo BLOCKED với hai loại này. Chỉ UI (không submit).
**Chuẩn bị (điều kiện tiên quyết):** Đọc profile của partner UI (`partner_profile`: code / type / tier) trước mọi lần login UI; mở wizard; hoàn tất step 1 (company/domain/country/contact).
**Các bước:**
1. Ở Deal info, deal type hiển thị đúng giá trị mà loại partner ánh xạ tới, và không có deal type nào khác.
   → Expected: vd partner Channel thấy badge read-only "Reseller"; không có "Referral" và "Co-sell".
2. Hoàn tất Deal info (plan/seats/date) → sang Summary.
   → Expected: tới Step 3 of 3 (Summary).
3. Summary giữ nguyên deal type đó.
   → Expected: Summary hiển thị **Deal type = <cùng giá trị>**.
**Expected (tổng):** Wizard cấp cho partner đúng deal type mà loại partner quy định, và giá trị đó giữ nguyên tới Summary.
**Ghi chú:** PASSED — verify lại 2026-10-14 (TC 12060208) trên PAR-016854 (Channel, Registered): badge **RESELLER**, Summary "Reseller", POST đăng ký gửi `dealType=reseller`. Lịch sử: đến 2026-10-09 wizard hiện cố định "Referral" cho mọi partner và TC viết cứng "Referral"; ngày 13–14/10 TC fail khi partner Channel được cấp đúng "Reseller" — vỡ là do chữ viết cứng, không phải product. Ánh xạ giờ nằm ở một chỗ (`utils/partner_rules.py`) cho mọi TC cần dùng. Câu hỏi mở cho PO (không phải lỗi test): bảng hoa hồng PRD ghi tier Registered không có Reseller margin ("—"), nhưng wizard hiện "Margin · 10%".
#### PARTNER_UI_MY_PIPELINE_009
**Mô tả:** Deal reseller có luồng billing reseller. Loại partner quyết định deal type (requirement 2.2), nên "chọn reseller" nghĩa là: wizard của partner Channel (Reseller/VAR) ở Reseller, và deal được tính theo mô hình MARGIN của reseller, không phải phí referral. Chỉ đi tới Summary — không submit, không tạo deal.
**Setup (điều kiện):** Loại partner của UI (`partner_profile`) ứng với deal type Reseller (`utils.partner_rules`), nếu không → BLOCKED. Mở wizard, hoàn tất bước 1.
**Các bước:**
1. Deal info là deal Reseller; chọn plan thì có giá.
   → Kỳ vọng: deal type RESELLER; sau khi chọn plan + 10 seat thì billing cycle được set và Estimated ACV có số tiền.
2. Summary tính deal theo mô hình margin reseller.
   → Kỳ vọng: có "Deal type Reseller", "Margin on Year-1 ACV", "Model Margin".
3. Estimated commission = tỉ lệ margin × Estimated ACV.
   → Kỳ vọng: có "Rate n%" và ESTIMATED COMMISSION = rate × Estimated ACV.
**Kỳ vọng tổng:** deal của partner reseller đi đúng luồng billing reseller, margin tính nhất quán.
**Ghi chú:** PASSED 2026-10-23 (TC 12060209: RESELLER, ACV ₹24,000, Rate 10% · Registered tier, commission ₹2,400). Trước đây BLOCKED (2026-07-27: wizard khi đó chỉ có badge "Referral" cố định). Negative: N/A — deal type không chọn được. Currency của deal theo plan (INR trên staging).

#### PARTNER_UI_MY_PIPELINE_023
**Mô tả:** Deal reseller KHÔNG có ô end-client price (PRD §1.2 / Scenario B: reseller tự đặt giá bán cho khách ngoài BlazeUp — nền tảng không hỏi và không lưu). Không submit, không tạo deal.
**Setup (điều kiện):** Như _009 — partner UI loại Reseller, wizard đã qua bước 1.
**Các bước:**
1. Deal info của deal reseller không hỏi end-client price.
   → Kỳ vọng: không có ô / nhãn nào khớp "end-client price", "customer price" hay "resale price".
2. Summary không hiện end-client price.
   → Kỳ vọng: có "Deal type Reseller" và không có end-client price.
**Kỳ vọng tổng:** wizard reseller không bao giờ thu end-client price.
**Ghi chú:** PASSED 2026-10-23 (TC 12060223). Trước đây BLOCKED (wizard chưa có reseller tới 2026-10-13). API tương ứng: PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_006 / _016.

#### PARTNER_UI_MY_PIPELINE_010
**Ghi chú (BLOCKED):** Chọn co-sell deal type → co-sell option captured. Blocked (verify live 2026-07-27): giống _009 — deal type wizard là badge "Referral" read-only không có selector; "Co-sell" không có trong UI. Không có control chọn co-sell. (API hỗ trợ `co_sell`.) Unblock khi wizard có deal-type selector với co-sell.
#### PARTNER_UI_MY_PIPELINE_011
**Mô tả test:** Summary review (step 3) hiển thị tất cả data đã nhập. Điền wizard với giá trị unique biết trước (company / domain / contact name / email) + deal info, tới Summary, xác nhận mọi giá trị nhập được hiển thị để review. Verify ở Summary (trước submit); không submit → không tạo deal.
**Chuẩn bị (điều kiện tiên quyết):** Mở wizard; điền step 1 (company/domain/country/contact) + Deal info (plan/seats/expected close date) với data biết trước.
**Các bước:**
1. Summary hiển thị các giá trị COMPANY + CONTACT đã nhập.
   → Expected: company name, domain, contact name, email (unique) đều hiển thị trên Summary.
2. Summary hiển thị các field phần DEAL.
   → Expected: Deal type = giá trị loại partner ánh xạ tới (`utils/partner_rules.py`; **Reseller** với partner test loại Channel), cùng Expected close date, Plan source, Country.
**Expected (tổng):** Summary phản ánh mọi giá trị đã nhập để review trước khi submit.
**Ghi chú:** PASSED — verify lại 2026-10-14 (TC 12060211). Fail ngày 13–14/10 chỉ vì bước 2 viết cứng "Referral"; deal type giờ lấy từ bảng quy tắc partner (xem _008). Verify lần đầu 2026-07-27. Dùng 4 text input unique (company/domain/contact/email) assert verbatim trên Summary → bằng chứng mạnh data nhập được hiển thị. Verify trước submit (không submit → không side-effect). Idempotency: N/A.
#### PARTNER_UI_MY_PIPELINE_012
**Mô tả test:** Performance — đăng ký deal hợp lệ trả success response trong 2 giây. Submit toàn bộ wizard với domain hợp lệ (available) và đo round-trip mạng của API register.
**Chuẩn bị (điều kiện tiên quyết):** Mở wizard; điền step 1 (company/domain/country/contact) + Deal info (plan/seats/expected close date) với domain unique available.
**Các bước:**
1. Submit deal.
   → Expected: `POST /v1/partner/portal/deals` trả **2xx** (201) + deal id.
2. Đo response time.
   → Expected: round-trip request→response **< 2000 ms** (đo từ network timing: responseEnd − requestStart; không tính UI render).
**Expected (tổng):** Đăng ký hợp lệ thành công và API trả về trong budget 2s.
**Ghi chú:** PASSED — verified 2026-07-27 (TC 12060212; quan sát ~642 ms). Đo round-trip API register (server + network), không tính UI render. Side-effect: submit tạo 1 deal thật (không có API xóa — xem _005; deal id đã log trong run). Staging chậm có thể vượt 2s → chạy lại trước khi file perf bug. Idempotency: N/A ở đây (duplicate-register là _022).
#### PARTNER_UI_MY_PIPELINE_013
**Mô tả test:** Performance/mobile — luồng đăng ký deal hoàn tất dưới 90 giây trên mobile viewport (375×812). Hoàn tất toàn bộ wizard + submit ở kích thước mobile, đo tổng thời gian flow (mở wizard → submitted).
**Chuẩn bị (điều kiện tiên quyết):** Resize page về 375×812; mở wizard.
**Các bước:**
1. Ở mobile, điền step 1 (company/domain/country/contact) và advance.
2. Điền Deal info (plan/seats/expected close date) và sang Summary.
3. Submit → register thành công và cả flow hoàn tất trong budget.
   → Expected: `POST /v1/partner/portal/deals` 2xx (201); thời gian từ mở wizard tới success response **< 90 s**.
**Expected (tổng):** Đăng ký hoàn tất được trên mobile trong 90 giây.
**Ghi chú:** PASSED — verified 2026-07-27 (TC 12060213; quan sát ~6 s, thừa dưới 90 s). Mọi control wizard (dropdown, date picker, submit) chạy được ở 375×812. Side-effect: submit tạo 1 deal thật (không có API xóa — xem _005; deal id đã log). Login UI partner có thể flaky (login page render chậm) → run có thể BLOCK do login timeout; chạy lại. Idempotency: N/A.
#### PARTNER_UI_MY_PIPELINE_014
**Mô tả test:** Mở My Pipeline (trang Deals) và xác nhận tất cả deal stage + count hiển thị — pipeline hiện 6 stage tab (All / Pending / Approved / Won / Lost / Expired), mỗi tab có count dạng số, cùng summary pipeline và nút Register. Read-only: hoạt động cả khi pipeline rỗng (count có thể = 0) — kiểm tra stage RENDER, không phụ thuộc dữ liệu cụ thể.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập một lần bằng user channel-partner; mở `/deals` qua shell và chờ READY_MARKER "Deal Pipeline".
**Các bước:**
1. Cả 6 stage tab hiển thị.
   → Expected: All, Pending, Approved, Won, Lost, Expired đều render (role=tab).
2. Mỗi stage tab hiển thị count dạng số.
   → Expected: mỗi tab có số nguyên ≥ 0 (vd "All 0").
3. Summary pipeline + nút Register hiển thị.
   → Expected: các card KPI tóm tắt (Total Estimated ACV (Won) / Pending approval / Won / Conflict detected) và nút "Register a deal" hiển thị.
**Expected (tổng):** Pipeline render đủ 6 stage + count + summary + Register CTA (không phụ thuộc số deal đang có).
**Ghi chú:** CẬP NHẬT 2026-10-21 theo redesign trang Deals: nút stage hiển thị "Stage (count)" (role=tab), dòng "… deals in your pipeline" thành 4 card KPI — bước 3 giờ kiểm các card đó. PASSED lại 2026-10-21. Trước đó: PASSED — verified 2026-07-24 (TC 12060214). Cả 6 stage render với count (0 trên pipeline test rỗng); summary + Register hiển thị. Content-test MY_PIPELINE đầu tiên — dựng nền page-object `DealsPage` (stage tabs, counts, controls) để các TC filter/card sau (_024/_025/_026/_027/_033) dùng lại. Negative: N/A — view read-only không có bề mặt input sai. Idempotency: N/A — read-only (không tạo gì).
#### PARTNER_UI_MY_PIPELINE_015
**Mô tả:** Mở chi tiết một deal Approved và xác nhận tab Activity Log hiện lịch sử đăng ký và duyệt, mỗi mục có người thực hiện đọc được và ngày.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 137 deal live ngày 2026-10-21, trong đó 4 deal Approved); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định. Sau đó chuyển sang stage Approved và mở drawer chi tiết của deal đầu tiên.
**Test Steps:**
1. Mở tab Activity Log → timeline hiển thị.
   → Expected: ít nhất 2 mục (registered + reviewed).
2. Mục đăng ký ghi tên partner và ngày.
   → Expected: mục "Deal registered" có người thực hiện là tên partner (không phải id) và có ngày.
3. Mục duyệt ghi tên người duyệt (người, không phải id) và ngày.
   → Expected: mục "Deal reviewed"/approved có người thực hiện là tên người duyệt và có ngày.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** timeline cho biết ai đăng ký, ai duyệt deal và khi nào.
**Ghi chú:** PASSED 2026-11-03 (TC 12060215) — Activity Log giờ hiện "Registered by Trang Le" / "Approved by QA Automation" (badge BlazeUp), mỗi mục có ngày bên dưới: người duyệt là tên, nên BUG-UI-015 không còn tái hiện. Đã sửa bộ đọc theo layout mới ("<Action> by <actor>" + dòng ngày; trước đọc "actor · date"). Trước đó: FAILED 2026-10-21 (TC 12060215) — bước 3: người duyệt hiện dạng user id thô (`6aa38ceace02b83220d35283`) thay vì tên — **BUG-UI-015** (Open, log ngày 2026-10-21). Drawer được redesign ngày 2026-10-21 thành các tab Deal / Plan / Earnings / Activity Log; timeline nằm ở Activity Log. Bước 2-3 soft-collect.
- PARTNER_UI_MY_PIPELINE_016 — BLOCKED (accept co-sell override proposal: wizard không cho chọn co-sell + cần proposal; feature absent)
- PARTNER_UI_MY_PIPELINE_017 — BLOCKED (Negative: co-sell override ≤ $100K không khả dụng: co-sell không có trên UI)
- PARTNER_UI_MY_PIPELINE_018 — BLOCKED (co-sell override > $100K yêu cầu written agreement: co-sell không có trên UI)
- PARTNER_UI_MY_PIPELINE_019 — BLOCKED (enrich khi blur domain hợp lệ: không có feature enrichment — verify live 2026-07-30, Headcount là dropdown "Select range" nhập tay + Logo là ô URL nhập tay; blur chỉ derive subdomain)
- PARTNER_UI_MY_PIPELINE_020 — BLOCKED (chọn modules of interest: wizard không có bước chọn modules — verify live 2026-07-30, step 2 chỉ có deal type/plan/seats/region/close date)
- PARTNER_UI_MY_PIPELINE_021 — BLOCKED (đăng ký lại conflict-lost prospect sau 90 ngày: cần deal conflict-lost aged 90 ngày — data theo thời gian, không có)
- PARTNER_UI_MY_PIPELINE_022 — BLOCKED (Negative: không partner nào đăng ký → commission không award — outcome behavior/backend, không có action UI partner). Cơ chế v1 (LLD `commission-recurring-accrual` §6.1): không đăng ký → không có deal WON gắn `wonTenantId` → event `payment.succeeded` cho tenant đó rơi vào `accrual_no_won_deal` và bị skip → không có row `ACCRUED`. Đây là assertion API/log (không có row ACCRUED sau payment cho tenant chưa attribute), không phải UI → nên đặt làm TC API accrual-negative thay vì UI.
#### PARTNER_UI_MY_PIPELINE_024
**Mô tả:** Click 1 deal row trong My Pipeline và xác nhận drawer Deal Detail mở tại chỗ (không đổi route).
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định.
**Test Steps:**
1. Click deal row đầu tiên → drawer Deal Detail mở.
   → Expected: dialog có heading "Deal Detail" hiển thị.
2. Drawer mở tại chỗ (URL vẫn ở /deals).
   → Expected: URL không đổi — detail là drawer, không phải route mới.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** row deal mở được drawer detail ngay trên trang pipeline.
**Ghi chú:** PASSED — verify 2026-10-14 (TC 12060224). Hết chặn sau khi BE fix `GET /v1/partner/portal/deals` (trước trả 400 "Invalid id: 'pro-v1'" với plan-ref slug cũ) — probe live lại 2026-10-02: 200, 20 row/trang, tổng 102. Negative/Idempotency: N/A — màn chỉ đọc.
#### PARTNER_UI_MY_PIPELINE_025
**Mô tả:** Mở nút Filter trên My Pipeline và xác nhận popover filter builder mở ra.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định.
**Test Steps:**
1. Click Filter → popover filter mở.
   → Expected: popover filter (radix) hiển thị.
2. Popover có filter builder (control 'Add Filter').
   → Expected: có control "Add Filter" trong popover.
3. '+ Add Filter' theo số field còn trống — thêm 1 dòng, hoặc bị disabled khi không còn field.
   → Expected: đọc danh sách field của combobox và số dòng đang dùng; còn field trống thì bấm thêm đúng 1 dòng (field + value); hết field thì '+ Add Filter' bị disabled.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** điểm vào advanced-filter mở được và tương tác được.
**Ghi chú:** PASSED 2026-11-03 (TC 12060225) sau khi đổi phạm vi bước 3: builder giờ chỉ có 1 field là Deal Type và dòng mở sẵn đã dùng nó, nên '+ Add Filter' bị **disabled** (probe live 2026-11-03) — BUG-UI-017 (nút enabled mà bấm không có tác dụng) không còn tái hiện. Nhánh thêm dòng sẽ chạy lại khi có field thứ hai. Trước đó: **Thêm bước 3 ngày 2026-10-21** cho **BUG-UI-017** (FE: bấm '+ Add Filter' không có phản hồi — automation đã tái hiện 2026-10-21, run_20261021_172600: bấm xong vẫn 1 dòng). FAILED từ 2026-10-21. PASSED — verify 2026-10-14 (TC 12060225). Hết chặn sau khi BE fix `GET /v1/partner/portal/deals` (trước trả 400 "Invalid id: 'pro-v1'" với plan-ref slug cũ) — probe live lại 2026-10-02: 200, 20 row/trang, tổng 102. **Re-scope:** intent gốc là "filter theo company text", nhưng portal **không có ô search tự do** — filter là "builder" radix (combobox field, mặc định Deal Type, + Add Filter). TC này cover điểm vào; áp filter và assert kết quả thu hẹp cần spec tương tác builder riêng (follow-up). Việc thu hẹp list thật đã cover ở _035 (stage control). Negative/Idempotency: N/A — chỉ đọc.
#### PARTNER_UI_MY_PIPELINE_026
**Mô tả:** Lọc pipeline theo Deal Type = Referral và xác nhận danh sách chỉ còn deal Referral.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 137 deal live ngày 2026-10-21, trong đó 4 deal Approved); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định. Điều kiện kiểm lúc chạy: có ít nhất một deal không phải Referral — duyệt MỌI trang (danh sách sắp theo ngày cập nhật; ngày 2026-10-27 deal non-Referral đầu tiên nằm ở trang 7), nếu không có thì BLOCKED.
**Test Steps:**
1. Áp Deal Type = Referral → có một filter đang bật.
   → Expected: nút Filter hiện "1 Filter"; danh sách tải lại (đọc tổng khi nó đã đổi, chờ tối đa 10 giây).
2. Mọi deal trong danh sách đều là Referral.
   → Expected: cột DEAL TYPE của mọi row là REFERRAL, trên mọi trang của danh sách đã lọc.
3. Tổng số giảm so với khi chưa lọc.
   → Expected: tổng ở footer "Showing a - b of N" nhỏ hơn trước khi lọc.
**Teardown:** không — filter là state phía client.
**Expected (tổng):** filter Deal Type thu hẹp pipeline. Bao luôn nửa "áp filter" của _025.
**Ghi chú:** PASSED 2026-10-27 hai lần (TC 12060226): 166 deal → 130 sau khi lọc, mọi trang đều Referral; **BUG-UI-016 không còn tái hiện** (chờ QA xem để close). Cùng ngày sửa 2 lỗi của test: điều kiện chỉ xét trang 1 (BLOCKED dù có deal Reseller ở trang 7) và bước 3 đọc tổng trước khi danh sách lọc tải xong (vẫn 166 → FAIL giả). Lịch sử: FAILED 2026-10-21 (TC 12060226) — bước 2-3: danh sách không đổi (vẫn còn row Reseller, tổng vẫn 137). FE có gửi `dealType=referral`; BE bỏ qua: `GET /v1/partner/portal/deals?dealType=referral|reseller|bogus` đều trả 200, tổng 137 (filter `status` thì có lọc). **BUG-UI-016** (BE, Open, 2026-10-21). Bước 2-3 soft-collect.
- PARTNER_UI_MY_PIPELINE_027 — BLOCKED (filter theo module: cùng deals-list 400 + không có concept "module" trong deal model/wizard)
#### PARTNER_UI_MY_PIPELINE_028
**Mô tả:** Xác nhận có thể thêm shared note từ drawer chi tiết của một deal Approved.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 137 deal live ngày 2026-10-21, trong đó 4 deal Approved); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định. Sau đó chuyển sang stage Approved và mở drawer chi tiết của deal đầu tiên.
**Test Steps:**
1. Drawer có control 'add note'.
   → Expected: có control thêm note (nút hoặc ô nhập) ở một trong bốn tab của drawer.
**Teardown:** không — không post gì.
**Expected (tổng):** partner thêm được shared note vào deal.
**Ghi chú:** FAILED 2026-10-21 (TC 12060228) — không tab nào có control thêm note; drawer chỉ hiện NOTES lúc đăng ký ở dạng chỉ đọc. **BUG-UI-018** (Minor/P3, để phase sau — FE chưa đủ resource). Bước 2 (post note, kiểm tác giả + thời gian) sẽ thêm khi có control.
#### PARTNER_UI_MY_PIPELINE_029
**Mô tả:** Xác nhận có thể upload document từ drawer chi tiết của một deal Approved.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 137 deal live ngày 2026-10-21, trong đó 4 deal Approved); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định. Sau đó chuyển sang stage Approved và mở drawer chi tiết của deal đầu tiên.
**Test Steps:**
1. Drawer có control upload document.
   → Expected: có control upload/attach hoặc file input ở một trong bốn tab của drawer.
**Teardown:** không — không upload gì.
**Expected (tổng):** partner đính kèm được document vào deal.
**Ghi chú:** FAILED 2026-10-21 (TC 12060229) — không tab nào có control upload. **BUG-UI-019** (Minor/P3, để phase sau). Bước 2 (upload, kiểm document hiện ra) sẽ thêm khi có control.
#### PARTNER_UI_MY_PIPELINE_030
**Mô tả:** Xác nhận chi tiết deal Approved hiện BlazeUp rep được assign khi SA duyệt.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 137 deal live ngày 2026-10-21, trong đó 4 deal Approved); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định. Sau đó chuyển sang stage Approved và mở drawer chi tiết của deal đầu tiên.
**Test Steps:**
1. Drawer hiện BlazeUp rep được assign.
   → Expected: có phần rep (tên, ảnh, email, link đặt lịch) ở một trong bốn tab của drawer.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** partner biết BlazeUp rep của deal đã duyệt là ai.
**Ghi chú:** **ĐÃ BỎ 27/11/2026 (TC 12060230 xoá khỏi code và registry).** Hệ thống không có flow cho nhân viên BlazeUp làm việc cùng partner trên deal, nên có gán rep hay không cũng không quan trọng với partner (QA quyết định 27/11/2026, theo PRD_CHANGES D6). Giữ mục này để còn lịch sử. 27/11/2026: BUG-UI-020 CLOSE — KHÔNG PHẢI BUG: PO đã dừng việc gán BlazeUp rep vào deal (PRD_CHANGES_vi.md D6, 05/11/2026); run_20261127_105736 vẫn không có phần rep, giờ là đúng. TC này cần đổi phạm vi hoặc bỏ. Trước đó: FAILED 2026-10-21 (TC 12060230) — không tab nào có phần rep, và deal trả về từ `GET /v1/partner/portal/deals` cũng không có field rep. **BUG-UI-020** (Minor/P3, để phase sau; BE + FE).
#### PARTNER_UI_MY_PIPELINE_031
**Mô tả:** Với deal Approved có protection clock đang chạy, "Request extension" phải mở form xin gia hạn protection.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 137 deal live ngày 2026-10-21, trong đó 4 deal Approved); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định. Sau đó chuyển sang stage Approved; ô PROTECTION của deal đầu tiên hiện số ngày còn lại.
**Test Steps:**
1. Deal actions → 'Request extension'.
   → Expected: menu "Deal actions" (⋮) của row có "Request extension" và chọn được.
2. Form xin gia hạn mở ra (lý do + submit).
   → Expected: một dialog xin gia hạn có ô lý do — không phải drawer Deal Detail thông thường.
**Teardown:** không — không submit gì.
**Expected (tổng):** partner bắt đầu được yêu cầu gia hạn protection từ pipeline.
**Ghi chú:** FAILED 2026-10-21 (TC 12060231) — "Request extension" mở đúng drawer Deal Detail giống "View details"; không có form, chỉ gửi `GET /portal/deals/{id}`. **BUG-UI-021** (FE, Open — FE xác nhận mục này đang để tạm, chưa làm). Bước submit sẽ thêm khi có form.
- _(chưa đánh số)_ Reseller tự mark deal Won — BLOCKED (reseller tự mark deal Won: wizard không cho chọn reseller)
- _(chưa đánh số)_ Tag reseller billing trên card pipeline — BLOCKED (card pipeline hiện tag reseller billing: deals-list 400 → không render card + không có reseller)
#### PARTNER_UI_MY_PIPELINE_032
**Mô tả:** Với partner có deal, bảng deals của My Pipeline render row và đủ các cột mong đợi.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định.
**Test Steps:**
1. Bảng deals hiện đúng các column header mong đợi.
   → Expected: header có DEAL ID, DOMAIN, DEAL TYPE, ESTIMATED ANNUAL, STATUS.
2. Có ít nhất 1 deal row được render.
   → Expected: ≥ 1 data row (không phải empty-state "No deals found").
3. Row đầu tiên có Deal ID và STATUS.
   → Expected: 2 ô đó không rỗng.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** danh sách deal render được (chính regression từng chặn _024/_025).
**Ghi chú:** PASSED — verify 2026-10-14 (TC 12060234). Negative/Idempotency: N/A — chỉ đọc.

#### PARTNER_UI_MY_PIPELINE_033
**Mô tả:** Stage control của pipeline lọc list theo đúng status đó.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định.
**Test Steps:**
1. Chọn 1 stage khác rỗng vừa 1 trang (1..20 deal).
   → Expected: có stage button (khác 'All') với count 1..20.
2. Click stage và list hiện đúng các deal của stage.
   → Expected: số row render = count của stage (poll — bảng re-render phía client).
3. Mọi row render có STATUS của stage đó.
   → Expected: STATUS từng row khớp stage.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** stage control thu hẹp list chính xác.
**Ghi chú:** PASSED — verify 2026-10-14 (TC 12060235). Stage control là BUTTON "<Stage> <count>" (All/Pending/Approved/In Progress/Won/Lost/Expired). Negative/Idempotency: N/A — chỉ đọc.

#### PARTNER_UI_MY_PIPELINE_034
**Mô tả:** Drawer Deal Detail hiện đúng thông tin của deal được click.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định.
**Test Steps:**
1. Drawer hiện section DEAL INFO và COMPANY INFO.
   → Expected: 2 heading section hiển thị trong drawer (mở từ row đầu ở Setup).
2. Drawer phản ánh đúng deal đã click (text company/domain xuất hiện).
   → Expected: 1 token từ ô DOMAIN của row xuất hiện trong dialog Deal Detail.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** drawer hiện đúng deal được click, không phải khung rỗng.
**Ghi chú:** PASSED — verify 2026-10-14 (TC 12060236). Negative/Idempotency: N/A — chỉ đọc.

#### PARTNER_UI_MY_PIPELINE_035
**Mô tả:** Phân trang — trang 2 load bộ deal khác.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định. Có hơn 1 trang deal (All > 20); nếu không TC báo BLOCKED.
**Test Steps:**
1. Nhảy sang trang 2 → trang deal mới load.
   → Expected: qua ô "Go to page", row đầu đổi và vẫn có row.
2. Deal đầu trang 2 khác trang 1.
   → Expected: Deal ID đầu trang 2 ≠ Deal ID đầu trang 1.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** phân trang pipeline load được row mới.
**Ghi chú:** PASSED — verify 2026-10-14 (TC 12060238). Footer: "Showing 1 - 20 of 102 | 20 / page | 1..6 | Go to page". Negative/Idempotency: N/A — chỉ đọc.

#### PARTNER_UI_MY_PIPELINE_036
**Mô tả:** DEAL TYPE / ESTIMATED ACV / STATUS của từng deal row hợp lệ.
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định.
**Test Steps:** (mỗi row 1 step, tối đa 5 row đầu; gom lỗi)
1..N. Row i: DEAL TYPE / ESTIMATED ACV / STATUS hợp lệ.
   → Expected: DEAL TYPE ∈ Referral/Reseller/Co-sell; ESTIMATED ACV có số tiền; STATUS ∈ Pending/Approved/Won/Lost/Expired/In Progress/Registered.
**Teardown:** không — chỉ đọc.
**Expected (tổng):** các cột có kiểu dữ liệu render giá trị hợp lệ trên mọi row.
**Ghi chú:** PASSED 2026-11-04 (TC 12060236): thêm 'rejected' vào danh sách status hợp lệ — pipeline có stage Rejected riêng từ 2026-11-03. PASSED — verify 2026-10-14 (TC 12060239). Soft-collect (`soft=gaps`) để 1 row lỗi không che row khác. Negative/Idempotency: N/A — chỉ đọc.

#### PARTNER_UI_MY_PIPELINE_037
**Mô tả:** Stage có count = 0 hiện empty state "No deals found".
**Setup (điều kiện trước):** Login 1 lần bằng user channel-partner dùng chung (partner CÓ deal — 102 deal live ngày 2026-10-02); mở `/deals` qua shell, chờ READY_MARKER "Deal Pipeline" và chờ danh sách deal ổn định.
**Test Steps:**
1. Tìm stage có số deal = 0.
   → Expected: có stage button hiện 0 (vd In Progress / Lost / Expired).
2. Chuyển sang stage đó → hiện empty state 'No deals found'.
   → Expected: message empty-state hiển thị.
3. Không có deal data row nào dưới stage rỗng.
   → Expected: 0 row có Deal ID "D#…" (row placeholder duy nhất là message empty-state).
**Teardown:** không — chỉ đọc.
**Expected (tổng):** stage rỗng hiện empty state rõ ràng, không còn row cũ.
**Ghi chú:** PASSED — verify 2026-10-14 (TC 12060240). Negative/Idempotency: N/A — chỉ đọc.

- PARTNER_UI_MY_PIPELINE_038 — BLOCKED (reseller tự xác nhận Won không cần SA duyệt: menu Deal actions phía partner chỉ có View details / Request extension, drawer deal không có nút Won / close; verify 2026-10-23)

#### PARTNER_UI_MY_PIPELINE_039
**Mô tả:** Thẻ pipeline của partner reseller có tag billing RESELLER (PRD §3 Scenario B, §4.5) — trên Pipeline Snapshot của dashboard và trong danh sách Deals.
**Setup (điều kiện):** Partner dùng chung có loại ứng với deal Reseller (`utils.partner_rules`), nếu không → BLOCKED. Chỉ đọc.
**Các bước:**
1. Mọi thẻ Pipeline Snapshot đều có tag deal type; có RESELLER.
   → Kỳ vọng: số tag REFERRAL / RESELLER / CO-SELL bằng số thẻ; có ít nhất 1 RESELLER.
2. Danh sách Deals (stage Won) có RESELLER ở cột DEAL TYPE.
   → Kỳ vọng: mọi DEAL TYPE là tag hợp lệ; có ít nhất 1 dòng RESELLER. (Won gọn trong 1 trang và chứa các deal reseller mà E2E UI won — tab "All" không sắp theo ngày tạo nên trang 1 có thể không có.)
**Kỳ vọng tổng:** deal reseller được gắn tag rõ ở mọi chỗ pipeline hiển thị.
**Ghi chú:** PASSED 2026-10-23 (TC 12060239: 9 thẻ snapshot đều có tag, có RESELLER; danh sách Won có dòng RESELLER). Quan sát cùng ngày: Pipeline Snapshot đã đổi giao diện — mỗi stage 1 cột (PENDING 129 · APPROVED 4 · IN PROGRESS 0 · WON 13), mỗi cột 3 thẻ + "Show all (N)".
#### PARTNER_UI_MY_PIPELINE_040
**Mô tả:** 3 chế độ xem của trang Deals (List / Grid / Board) hiện cùng một pipeline. Chế độ xem được giữ trên URL (`?view=grid|board`), nên reload vẫn giữ. Board view không có tab trạng thái: có tổng "N deals", mỗi trạng thái mở một cột và dòng cuối "Closed: Rejected n Lost n Expired n".
**Setup (điều kiện):** Channel partner ở /deals (List view).
**Các bước:**
1. Mặc định là List view: có bảng và các tab trạng thái.
   → Kỳ vọng: "List view" được chọn; bảng hiện; đọc All (N) và số đếm của từng tab.
2. Grid view → mỗi deal một thẻ, trang đầu.
   → Kỳ vọng: `?view=grid`; "Grid view" được chọn; min(20, N) thẻ.
3. Board view → tổng, các cột và 'Closed:' bằng số trên tab.
   → Kỳ vọng: `?view=board`; "N deals" = All (N); PENDING / APPROVED / IN PROGRESS / WON và Rejected / Lost / Expired = số trên tab tương ứng.
4. Reload vẫn ở Board view.
   → Kỳ vọng: vẫn `?view=board`, cùng "N deals".
5. List view → về lại bảng.
   → Kỳ vọng: "List view" được chọn, bảng hiện, All (N) không đổi.
**Kỳ vọng tổng:** đổi chế độ xem không làm thay đổi nội dung pipeline.
**Ghi chú:** PASSED 2026-10-30 (TC 12060240) — 177 deal: Pending 140, Approved 6, In Progress 0, Won 20, Rejected 5, Lost 6, Expired 0 ở mọi chế độ xem.
#### PARTNER_UI_MY_PIPELINE_041
**Mô tả:** Board view: mỗi cột hiện các thẻ đầu tiên kèm "Show N more", cộng lại bằng số của cột, đúng như `GET …/partner/portal/deals/board?perColumn=5` trả về; "Show N more" tải thêm thẻ và tổng không đổi.
**Setup (điều kiện):** Channel partner mở /deals?view=board; ghi lại response board.
**Các bước:**
1. Mỗi cột: số thẻ hiện + 'Show N more' = số của cột = API.
   → Kỳ vọng: số của cột = API; số thẻ hiện = số deal API trả (≤ 5); thẻ + more = số của cột.
2. 'Show N more' tải thêm thẻ, tổng không đổi.
   → Kỳ vọng: cột đầu tiên có "more" tăng thêm thẻ; thẻ + more vẫn = số của cột.
**Kỳ vọng tổng:** board không làm mất hay thêm deal.
**Ghi chú:** PASSED 2026-11-01 (TC 12060241) — Pending 5 + 135 → 25 + 115, Approved 5 + 1, Won 5 + 15. Thẻ được đếm theo tag loại deal (thẻ cũ in ngày chứ không in "N days ago").
#### PARTNER_UI_MY_PIPELINE_042
**Mô tả:** Group By Status / Deal Type / Tier giữ đủ deal và xếp các giá trị giống nhau liền nhau (không có tiêu đề nhóm), ghi lên URL (`?group=status|dealType|tier`); None trở về danh sách thường.
**Setup (điều kiện):** Channel partner ở /deals.
**Các bước:**
1. Group By Status.
   → Kỳ vọng: `?group=status`; tổng không đổi; STATUS thành khối ở trang 1.
2. Group By Deal Type.
   → Kỳ vọng: `?group=dealType`; tổng không đổi; DEAL TYPE thành khối.
3. Group By Tier.
   → Kỳ vọng: `?group=tier`; tổng không đổi (bảng không có cột tier để kiểm khối).
4. Group By None → về danh sách thường.
   → Kỳ vọng: không còn `?group=`; tổng không đổi.
**Kỳ vọng tổng:** nhóm chỉ sắp xếp lại, không lọc bớt.
**Ghi chú:** PASSED 2026-11-01 (TC 12060242) — 177 deal ở mọi cách nhóm.
#### PARTNER_UI_MY_PIPELINE_043
**Mô tả:** 4 card tổng ở Deals bằng `GET …/partner/portal/deals/stats`: Total Estimated ACV (Won) ↔ wonEstimatedAcvCents, Pending approval ↔ byStatus.registered, Won ↔ wonCount, Conflict detected ↔ conflictedCount.
**Setup (điều kiện):** Channel partner mở /deals; ghi lại response stats.
**Các bước:**
1. Total Est. ACV (Won) / Pending approval / Won / Conflict = API.
   → Kỳ vọng: mỗi card bằng field của nó (ACV chấp nhận giá trị HOẶC giá trị / 100 — xem COMMISSIONS_013 về đơn vị).
**Kỳ vọng tổng:** các card hiện số liệu thật của pipeline.
**Ghi chú:** PASSED 2026-11-01 (TC 12060243) — $5,040,804 / 140 / 20 / 1.
#### PARTNER_UI_MY_PIPELINE_044
**Mô tả:** Sắp xếp cột 2 chiều (ở server: `?sort=<key>:<dir>`, `aria-sort` trên header, request gửi `sort=prospectName|updatedAt:<dir>`), 50 dòng mỗi trang và trang cuối.
**Setup (điều kiện):** Channel partner ở /deals (177 deal).
**Các bước:**
1. COMPANY: tăng dần, rồi giảm dần.
   → Kỳ vọng: `?sort=company:asc|desc`; aria-sort ascending / descending; trang 1 đúng thứ tự (không phân biệt hoa thường / theo locale); và trang 1 asc + trang 1 desc cùng khớp MỘT thứ tự không phân biệt hoa thường — không tên nào ở trang 1 desc đứng trước tên cuối của trang 1 asc, không tên nào ở trang 1 asc đứng sau tên cuối của trang 1 desc.
2. LAST UPDATED: tăng dần, rồi giảm dần.
   → Kỳ vọng: `?sort=lastUpdated:asc|desc`; ngày ở trang 1 đúng thứ tự.
3. 50 / page → trang 1 có 50 deal.
   → Kỳ vọng: 50 dòng; "1 - 50 of N".
4. Tới trang cuối → kết thúc đúng ở tổng.
   → Kỳ vọng: khoảng hiển thị kết thúc ở N; N − 50 × (số trang − 1) dòng.
**Kỳ vọng tổng:** sắp xếp cả danh sách theo cách người đọc hiểu; phân trang phủ hết deal.
**Ghi chú:** FAILED 2026-11-01 (TC 12060244, **BUG-UI-043**), chỉ ở bước 1: COMPANY sắp xếp PHÂN BIỆT HOA THƯỜNG (theo mã ký tự) — giảm dần liệt kê mọi tên viết thường ("vinhome" … "aaa") trước "Vinfast"; tăng dần đưa "BU", "Dell3", "Green SM" lên trước "aaa", "abc", "dell" (chính API trả thứ tự đó cho `sort=prospectName:desc`). Trang Team sắp xếp không phân biệt hoa thường. Bước 2–4 PASS. Bản đầu đọc bảng lúc còn đang vẽ lại sau khi sắp xếp (dòng cũ còn ở trên) — page object giờ chờ response sắp xếp và chờ bảng ổn định. 2026-11-02 (run_20261102_130335) TC PASS dù bug vẫn còn — XANH GIẢ: một deal mới đẩy "Vinfast" sang trang 2, nên trang 1 asc toàn tên viết hoa ("123123" … "Phat Dat Computer 93d004") còn trang 1 desc toàn tên viết thường ("vinhome" … "aaa"), mỗi trang tự nó đều đúng thứ tự. Bước 1 nay có thêm phép so chéo giữa hai trang, bắt được bug từ chính hai trang đó ("aaa", "ab", "abc", "dell" phải đứng trước "Phat Dat…"; "BU", "Dell3" … phải đứng sau "aaa"), bất kể tên rơi vào trang nào.
#### PARTNER_UI_MY_PIPELINE_045
**Mô tả:** Menu ⋮ của mỗi deal phù hợp với trạng thái: ở mọi trạng thái có deal, "View details" mở đúng deal; "Request extension" là xin SA gia hạn BẢO VỆ deal (PRD §5.2 / OQ-20 — gia hạn thủ công sau khi hết hạn), nên deal đã đóng (Won, Lost, Rejected) không được có mục này. Chỉ đọc: không bao giờ mở yêu cầu gia hạn.
**Setup (điều kiện):** Channel partner ở /deals; các trạng thái có ≥ 1 deal.
**Các bước:**
1–N. Với từng trạng thái có deal: menu ⋮ phù hợp trạng thái.
   → Kỳ vọng: có "View details" và mở đúng deal của dòng; ở Won / Lost / Rejected không có "Request extension".
**Kỳ vọng tổng:** menu chỉ đưa ra những gì hợp lý với deal.
**Ghi chú:** FAILED 2026-11-01 (TC 12060245, **BUG-UI-044**): mọi trạng thái — Pending, Approved, Won, Lost, Rejected — đều có "View details" + "Request extension"; "View details" mở đúng deal ở mọi trạng thái. Kỳ vọng cho deal đã đóng suy ra từ PRD §5.2 (gia hạn bảo vệ); chờ product xác nhận.

#### PARTNER_UI_MY_PIPELINE_046
**Mô tả:** Requirement 13.1 (Published Plan Selection): dropdown Plan ở bước 2 của wizard Register-a-Deal liệt kê đúng các plan published thuộc edition chuẩn (starter / pro / enterprise) trong catalog — không thiếu, không thừa.
**Setup (điều kiện):** Danh sách plan published edition chuẩn đọc từ catalog SA (`GET /sa-plans-api/v1/billing-plans?status=published`); phiên portal của partner Channel dùng chung.
**Các bước:**
1. Mở Deals → Register a deal; điền bước 1 (company, domain, country đầu tiên, contact) → Next.
   → Kỳ vọng: bước 2 / 3.
2. Mở dropdown Plan.
   → Kỳ vọng: mỗi plan published edition chuẩn có 1 option (khớp theo display name), không có option nào khác.
**Kỳ vọng tổng:** partner chỉ chọn được plan published edition chuẩn.
**Ghi chú:** PASSED 2026-11-04 (TC 12060246, run_20261104_154321): 3 option = Enterprise Test New (v3), QA Pro Monthly Oct27, Testing (v3). Chỉ đọc (không submit): negative / idempotency N/A — bản API PARTNER_API_PARTNER_PORTAL_014 kiểm plan draft / archived. Plan được chọn ở bước Plan của wizard — plan có sẵn do SA tạo hoặc mode Custom (team, 2026-11-04; câu chữ "sau khi Won" của 13.1 trong file requirement đã cũ — `PRD_CHANGES_vi.md` D5). Mode Custom thuộc 13.2 / 13.3 (M5), TC này không phủ.
### UI · PARTNER_PORTAL_SHELL

#### PARTNER_UI_PARTNER_PORTAL_SHELL_001
**Mô tả test:** Mở tất cả route nav chính của shell partner portal và xác nhận mỗi trang render đúng nội dung (đúng page content, không có lỗi micro-frontend). Một test lặp đi qua tất cả trang bằng URL trực tiếp và thu thập failure → một verdict duy nhất nêu trang nào lỗi.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập một lần bằng user channel-partner đã cấu hình (login UI partner cache theo session). Warm up SPA (mở Dashboard một lần) để trang đầu trong vòng lặp không bị tính chi phí bootstrap một lần.
**Các bước:** (mỗi trang = 1 `page.goto(route)`; chờ READY_MARKER trong `<main>` — fast-fail nếu hiện panel MFE "Something went wrong" — **rồi** assert content đã load: không có banner "Failed to load"/"Please refresh and try again" trong `<main>`) — nav chính verify lại live 2026-09-30:
1. Dashboard → `/dashboard` → Expected: title **"Tier & Performance"** hiện + không banner lỗi. → **PASS**
2. Deals → `/deals` → Expected: **"Deal Pipeline"** hiện + không banner lỗi. → **PASS**
3. Commissions → `/commissions` → Expected: **"Commissions"** hiện + không banner lỗi. → **PASS**
4. Team → `/team` (trước là Directory `/directory`, đổi tên 2026-10-22; route cũ tự chuyển) → Expected: **"Team"** hiện + không banner lỗi. → **PASS**
5. Resources → `/resources` → Expected: **"Resources"** hiện + không banner lỗi. → **PASS**
**Expected (tổng):** Cả 5 trang chính render module VÀ content (không panel MFE, không banner lỗi load data); trang hỏng fast-fail và nêu tên trang.
**Ghi chú:** PASSED — verify 2026-09-30 (TC 12060101), 5/5 trang. **My Apps đã bị bỏ (2026-09-30):** portal không còn mục nav "My Apps" và `/apps` hiện trang 404, nên đã bỏ section này khỏi test (BUG-UI-001 — My Apps "Failed to load your apps" — không còn áp dụng/có thể đóng). Check readiness vẫn giữ assert banner lỗi content sau marker (chỉ check marker từng cho FALSE PASS khi heading render nhưng data lỗi). **Map plan-vs-live:** plan ghi "My Pipeline / My Clients / Training", nhưng nav live là Dashboard / Deals / Commissions / Directory / Resources ("My Pipeline" = trang Deals, title "Deal Pipeline"). Negative: N/A (smoke load trang không có input sai; case trang hỏng/lỗi content đã tích hợp sẵn). Idempotency: N/A (chỉ điều hướng read-only).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_002
**Mô tả test:** Mở partner portal ở mobile viewport phổ biến (375×812) và xác nhận shell vẫn dùng được trên mọi trang nav chính — trang render, sidebar nav vẫn truy cập được, và layout KHÔNG tràn ngang (không bị cắt nội dung / cuộn ngang) — rồi tap một link sidebar để chứng minh điều hướng mobile hoạt động. Một test lặp thu thập failure theo trang → một verdict.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập một lần bằng user channel-partner đã cấu hình; resize page về 375×812; warm up SPA (mở Dashboard một lần).
**Các bước:** (mỗi trang ở mobile width: READY_MARKER của shell hiện + ≥1 nav link hiện + tràn ngang ≤ 5px cho scrollbar) — verify lại live 2026-09-30:
1. Dashboard `/dashboard` → Expected: render, nav truy cập được, không tràn ngang. → **PASS**
2. Deals `/deals` → Expected: không tràn ngang. → **PASS** (ngày 2026-07-24 tràn +162px — đã fix).
3. Commissions `/commissions` → Expected: không tràn ngang. → **PASS**
4. Directory `/directory` → Expected: không tràn ngang. → **FAIL** — tràn viewport 375px **+93px**: nút "Invite User" lòi ra 93px và bảng member (MEMBER / ROLE / STATUS / LAST LOGIN) rộng hơn viewport ~607px mà không có container cuộn ngang, nên cả trang bị cuộn ngang (`scrollWidth` 468 so với 375).
5. Resources `/resources` → Expected: không tràn ngang. → **PASS**
6. Mở ☰ "Open menu" trên top bar (ở 375px sidebar nằm ngoài màn hình), tap link Commissions → Commissions route + render. → **PASS** (nav mobile dùng được).
**Expected (tổng):** Mọi trang chính vừa viewport mobile (không tràn ngang), nav truy cập được; tap nav route đúng.
**Ghi chú:** PASSED 2026-11-03 (TC 12060102) — cả 5 trang vừa 375px (gồm /deals và /commissions, nên BUG-UI-002 và BUG-UI-022 không còn tái hiện). Bước 6 giờ mở ☰ "Open menu" trước: sidebar ở mobile đã chuyển sang dạng trượt ra, tap thẳng bị timeout (element không hiển thị). Trước đó: FAILED 2026-10-22 — sau redesign Deals/Commissions, /deals tràn 375px +239px (**mở lại BUG-UI-002**) và /commissions +210px (**BUG-UI-022**); Dashboard, Team, Resources vẫn vừa. Trước đó: PASSED — verify lại 2026-10-09 và 2026-10-14 (TC 12060102): `/directory` giờ đã vừa viewport mobile, nên marker `be_gap` đã được gỡ (2026-10-13) và TC quay lại merge gate. Lịch sử bên dưới. Trước đây FAILED có chủ đích — verify 2026-09-30. 4/5 trang vừa + nav mobile OK; **chỉ `/directory` tràn (+93px)** = lỗi responsive layout (**confirm với FE**; theo dõi ở **BUG-UI-013** — BUG-UI-010 là cùng defect, đã close 2026-10-08 nên row còn hiệu lực là 013; khác BUG-UI-002 (Deals, nay đã fix)). **My Apps đã bị bỏ (2026-09-30):** không còn nav, `/apps` → 404, nên đã bỏ khỏi test. Negative: N/A (smoke responsive không có input sai; case "layout không vừa" chính là thứ nó check). Idempotency: N/A (chỉ điều hướng/resize read-only).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_003
**Ghi chú (BLOCKED):** Partner dual-account chuyển đổi giữa dashboard **Pack** và **Channel**. Không thể tự động hóa — tính năng lẫn test data đều chưa có trên staging (verify live 2026-07-24): (a) **không có account-switcher** trong portal shell — chữ "Select" ở header là badge **tier** (tier=`select`), không phải công tắc đổi account; profile menu chỉ có Profile/Logout; (b) partner đang đăng nhập là **single account** — `GET /v1/partner/auth/me` trả về 1 `partnerId`, `type:"channel"`, `tier:"select"`, không có mảng accounts; (c) **không có khái niệm "Pack"** — enum partner `type` là channel/referral/msp/system_integrator (không có "pack"), nên không thể biểu diễn dual-account Pack↔Channel. Unblock khi BE ship multi-account membership (1 user → 1 account Pack + 1 Channel) + account switcher ở shell, VÀ có test partner dual-account.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_004
**Mô tả:** Nút đổi ngôn ngữ ở header (EN ↔ Tiếng Việt) dịch mọi trang của portal và giữ nguyên sau reload. Lựa chọn lưu trong trình duyệt (localStorage `pp_lang`) và phản ánh lên `<html lang>`.
**Setup (điều kiện):** Channel partner đã đăng nhập (phiên mới), portal đang tiếng Anh.
**Các bước:**
1. Portal bắt đầu bằng tiếng Anh.
   → Kỳ vọng: `<html lang>` = en; tiêu đề Dashboard là "Dashboard".
2. Chọn Tiếng Việt → mọi trang hiện tiếng Việt.
   → Kỳ vọng: `<html lang>` = vi, lưu vi; tiêu đề: /dashboard "Tổng quan", /deals "Danh sách giao dịch", /commissions "Hoa hồng", /clients "Khách hàng của tôi", /team "Nhóm", /resources "Tài nguyên", /profile "Hồ sơ".
3. Reload vẫn giữ Tiếng Việt.
   → Kỳ vọng: tiêu đề Dashboard vẫn "Tổng quan"; `<html lang>` = vi.
4. Chọn English → về tiếng Anh, reload vẫn giữ.
   → Kỳ vọng: `<html lang>` = en; /deals là "Deal Pipeline".
**Kỳ vọng tổng:** đổi ngôn ngữ dịch toàn bộ portal và được ghi nhớ.
**Ghi chú:** PASSED 2026-10-30 (TC 12060104). Mỗi trang chỉ được mở khi mạng đã yên: reload toàn trang lúc request làm mới token (do bấm đổi ngôn ngữ) còn đang chạy đã làm mất phiên (lần chạy đầu) — người dùng không chuyển trang trong vài mili-giây sau khi bấm. Cleanup luôn trả về tiếng Anh kể cả khi fail.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_005
**Mô tả:** Logout từ menu avatar kết thúc phiên: hiện màn hình login, nút Back của trình duyệt không đưa lại trang portal, và không mở được trang nào bằng URL nếu không đăng nhập lại — không có dữ liệu portal nào được trả về sau khi logout.
**Setup (điều kiện):** Channel partner đã đăng nhập; mở /dashboard rồi /deals, để Back sau Logout rơi vào một trang portal (chỉ có 1 trang thì Back ra khỏi site).
**Các bước:**
1. Menu avatar có Profile và Logout.
   → Kỳ vọng: các mục = Profile, Logout.
2. Logout → màn hình login.
   → Kỳ vọng: ở /login; token phiên (sessionStorage `pp_refresh_token`) đã bị xoá.
3. Back của trình duyệt không hiện dữ liệu portal và quay về màn hình login.
   → Kỳ vọng: không có 2xx nào từ …/partner/portal|directory/…; về lại /login.
4. Mở trang bằng URL thì bị hỏi đăng nhập lại.
   → Kỳ vọng: /dashboard và /deals → /login; vẫn không có dữ liệu portal.
**Kỳ vọng tổng:** sau Logout không truy cập được gì của portal nếu chưa đăng nhập lại.
**Ghi chú:** PASSED 2026-10-30 (TC 12060105).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_006
**Mô tả:** Trang Profile (menu avatar → Profile) hiện đúng tài khoản đang đăng nhập như `GET …/partner/auth/me` trả về.
**Setup (điều kiện):** Channel partner đã đăng nhập; mở /profile và ghi lại response `GET …/auth/me`.
**Các bước:**
1. Tên, email và badge hạng khớp tài khoản.
   → Kỳ vọng: "firstName lastName", email, "<Tier> Partner" trong card thông tin.
2. Partner ID / Partner Name / Role / Type khớp tài khoản.
   → Kỳ vọng: partnerId, partnerName, role (admin → Admin), type (channel → Channel).
3. Card 2FA phản ánh trạng thái đăng ký 2FA của tài khoản.
   → Kỳ vọng: "Enabled" khi `mfaEnrolled` là true.
**Kỳ vọng tổng:** profile hiện đúng tài khoản.
**Ghi chú:** PASSED 2026-10-30 (TC 12060106).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_007
**Mô tả:** URL không tồn tại trên portal hiện trang 404 ("404 — The page you are looking for does not exist." + Back, không có sidebar), và nút Back đưa về trang người dùng vừa ở, vẫn đăng nhập.
**Setup (điều kiện):** Channel partner đã đăng nhập, ở /dashboard.
**Các bước:**
1. URL không tồn tại hiện trang 404, không có nội dung portal.
   → Kỳ vọng: thông báo 404; không có sidebar; không bị đăng xuất.
2. Back quay về trang trước đó, vẫn đăng nhập.
   → Kỳ vọng: /dashboard hiện ra; không về /login.
**Kỳ vọng tổng:** link gõ sai được xử lý và người dùng quay lại đúng chỗ.
**Ghi chú:** PASSED 2026-11-01 (TC 12060107). Bấm Back khi trang 404 đã yên mạng: trang này vẫn làm mới phiên sau khi hiện chữ, rời trang lúc request làm mới token (dùng một lần) đang chạy thì mất phiên (các lần chạy đầu; cùng kiểu với SHELL_004). Đường dẫn sai lồng trong một mục (/deals/xyz/abc) hiện trang của mục đó chứ không phải 404.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_008
**Mô tả:** Sidebar portal mặc định thu gọn (chỉ icon, mỗi icon vẫn có tên cho trình đọc màn hình), mở rộng ra thì hiện nhãn, bấm điều hướng được ở cả hai trạng thái và thu gọn lại được.
**Setup (điều kiện):** Channel partner đã đăng nhập, ở /dashboard.
**Các bước:**
1. Mặc định thu gọn: chỉ icon, mỗi icon vẫn có tên, nút "Expand sidebar".
   → Kỳ vọng: `data-state` collapsed; rộng 48 px; không hiện nhãn; 6 link có tên Dashboard / Deals / Commissions / My Clients / Team / Resources; có nút "Expand sidebar".
2. Mở rộng → hiện nhãn, 240 px, nội dung bị đẩy sang, nút "Collapse sidebar".
   → Kỳ vọng: `data-state` expanded; 240 px; hiện đủ 6 nhãn; trang bắt đầu từ 240 px trở sang phải (không bị che); có nút "Collapse sidebar".
3. Bấm nhãn "Commissions".
   → Kỳ vọng: mở /commissions, mục đó được đánh dấu đang chọn (`aria-current=page`), tiêu đề "Commissions".
4. Thu gọn → lại chỉ icon; bấm icon "Deals".
   → Kỳ vọng: thu gọn, 48 px; mở /deals và mục đó được đánh dấu đang chọn.
**Kỳ vọng tổng:** sidebar dùng được cả khi thu gọn lẫn mở rộng.
**Ghi chú:** PASS 2026-11-02 (TC 12060108). Probe cùng ngày: sidebar đang mở sẽ tự đóng sau khi bấm một mục và khi reload (không giữ trạng thái) — TC mở lại trước khi thu gọn.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_009
**Mô tả:** Bật dark mode ở trang đăng nhập thì giữ nguyên sau reload và sau khi đăng nhập, và chuyển lại light được. Nút chuyển chỉ có ở trang đăng nhập (trong portal đã đăng nhập — header hay Profile — không có); lựa chọn lưu trong trình duyệt này (localStorage `theme_mode`, class trên `<html>`).
**Setup (điều kiện):** Trình duyệt mới, chưa đăng nhập (tài khoản channel dùng chung + 2FA cho bước 4).
**Các bước:**
1. Trang đăng nhập mặc định light.
   → Kỳ vọng: `<html>` light; nền trắng; có nút "Switch to dark mode".
2. Bấm "Switch to dark mode".
   → Kỳ vọng: `<html>` dark; nền tối; `theme_mode` = dark; nút đổi thành "Switch to light mode".
3. Reload.
   → Kỳ vọng: vẫn dark.
4. Đăng nhập (+ 2FA).
   → Kỳ vọng: Dashboard cũng dark.
5. Logout → "Switch to light mode" → reload.
   → Kỳ vọng: light lại, nền trắng, `theme_mode` = light.
**Teardown:** `theme_mode` được đặt lại light kể cả khi có bước lỗi.
**Kỳ vọng tổng:** lựa chọn theme được giữ qua reload và qua đăng nhập.
**Ghi chú:** PASS 2026-11-02 (TC 12060109). User đã đăng nhập không đổi được theme nếu không logout (trong portal không có nút chuyển) — chỉ ghi nhận, không assert; cần hỏi product có nên đặt nút ở header / Profile không.
### UI · PARTNER_TEAM

**Sửa lại (2026-07-30):** nav partner portal có **6 mục** — Dashboard, Deals, Commissions, **Directory**, Resources, My Apps (**cập nhật 2026-09-30:** đã bỏ My Apps → còn 5 mục). Ghi chú cũ ở đây nói sai "5 nav / không có UI team" — đó là false-negative do probe chờ quá ngắn (bài học `probe-mfe-with-long-wait`). `/directory` chính là trang team-members của partner.
#### PARTNER_UI_PARTNER_TEAM_001
**Mô tả test:** Mời member vào team từ Team → "Add member": dialog hỏi email + tên + role và không hỏi mật khẩu (member tự đặt từ link một lần trong mail), gửi được lời mời, member hiện PENDING với role đã chọn, và "Cancel invitation" xoá lại được.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập user channel-partner (stgpartners, 2FA); mở trang Team (`/team`) và chờ READY_MARKER "Team".
**Các bước:**
1. Bảng member + nút "Add member" render.
   → Expected: cột MEMBER / ROLE / STATUS / EMAIL / LAST ACTIVITY + nút "Add member".
2. Dialog hỏi email + tên + role, không có mật khẩu, và giải thích link.
   → Expected: Email*, First name*, Last name*, Role (mặc định "Viewer"); KHÔNG có ô mật khẩu; có dòng "We'll email them a link to set their own password. It's valid for 72 hours and works once."
3. Bấm Send Invite.
   → Expected: `POST /v1/partner/directory/users` 2xx; toast "Invitation sent to <email>. The link expires in 3 days."
4. Search member.
   → Expected: có trong danh sách với role VIEWER, status PENDING.
5. ⋮ → Cancel invitation.
   → Expected: member biến mất khỏi danh sách.
**Teardown:** nếu có bước lỗi trước bước 5 thì huỷ lời mời (SA API `…/cancel-invitation`, không được thì qua menu của dòng).
**Expected (tổng):** lời mời được tạo với đúng role, hiện PENDING, và rút lại được.
**Ghi chú:** PASS 2026-11-02 (TC 12060601) — viết lại theo flow mời qua link trong mail (2026-11-01): trước đó dialog có ô mật khẩu tạm và hiện credential "User invited" một lần, member được tạo Active và không xoá được (mỗi lần chạy để lại 1 member). Giờ chạy xong không để lại gì. Lời mời từ portal KHÔNG bị giới hạn số lời mời phía SA (429 `invite_rate_limited`, 2026-11-02).
- PARTNER_UI_PARTNER_TEAM_002 — BLOCKED (tạo campaign referral link: không tìm thấy UI referral-link trên `/directory`; feature chưa định vị được trên partner portal — recheck khi có khu referral-link)
- PARTNER_UI_PARTNER_TEAM_003 — BLOCKED (copy referral link: giống trên — không tìm thấy UI referral-link)
#### PARTNER_UI_PARTNER_TEAM_004
**Mô tả:** 3 thẻ tóm tắt trên `/team` ("Team members", "Active members", "Pending invitations") là số đếm của danh sách bên dưới.
**Setup (điều kiện):** Admin của partner Channel dùng chung (`PARTNER_CHANNEL_*`) ở `/team`. Chỉ đọc.
**Các bước:**
1. Đọc 3 thẻ tóm tắt.
   → Kỳ vọng: thẻ nào cũng có số.
2. So "Team members" với tổng của danh sách (pager "Showing … of N", không filter).
   → Kỳ vọng: bằng nhau.
3. Lần lượt filter Status = Active, Pending, Deactivated và đọc tổng mỗi lần.
   → Kỳ vọng: "Active members" = tổng Active; "Pending invitations" = tổng Pending; Active + Pending + Deactivated = "Team members".
**Teardown:** không có.
**Kỳ vọng tổng:** thẻ không bao giờ lệch với danh sách.
**Ghi chú:** PASS 2026-10-28. Các thẻ load bằng request riêng nên có thể chậm hơn bảng — page object poll tới khi có số.

#### PARTNER_UI_PARTNER_TEAM_005
**Mô tả:** Group By, Filter và Search thu hẹp danh sách member đúng; search không khớp thì hiện empty state.
**Setup (điều kiện):** Như _004. Chỉ đọc.
**Các bước:**
1. Group By = Role.
   → Kỳ vọng: ở trang 1 mỗi role nằm thành một khối (build này chỉ sắp xếp, không vẽ tiêu đề nhóm).
2. Group By = Status.
   → Kỳ vọng: mỗi status nằm thành một khối.
3. Filter Status = Deactivated, rồi (view mới) Role = Admin.
   → Kỳ vọng: mọi dòng đều DEACTIVATED / mọi dòng đều ADMIN.
4. Search email của chính admin, rồi search tên trên dòng đó.
   → Kỳ vọng: search email ra đúng member đó; search tên thì mọi dòng đều chứa tên, có cả member đó.
5. Search một chuỗi không member nào có.
   → Kỳ vọng: empty state "No matching members", 0 dòng.
**Teardown:** không có.
**Kỳ vọng tổng:** mọi điều khiển xem đều thu hẹp đúng như nhãn.
**Ghi chú:** PASS 2026-10-28. Group By chỉ sắp xếp các dòng (build này không có tiêu đề nhóm). Empty state "No matching members" được vẽ như một dòng của bảng, nên dòng member được đếm là dòng có email. Filter Status = Deactivated ứng với `?status=suspended`.

#### PARTNER_UI_PARTNER_TEAM_006
**Mô tả:** Menu ⋮ "Member actions" của mỗi member chỉ có các thao tác hợp với trạng thái, và admin không tự disable được chính mình.
**Setup (điều kiện):** Như _004. Chỉ đọc; chỉ khi partner không có member nào bị deactivate thì mới tạo một member (qua API SA) rồi disable; partner phải có một lời mời PENDING hoặc INVITE EXPIRED.
**Các bước:**
1. Mở menu của một member active (không phải admin).
   → Kỳ vọng: View details / Reset Password / Unlock / Disable.
2. Mở menu của một member đã deactivate.
   → Kỳ vọng: View details / Reset Password / Unlock / Enable.
3. Mở menu của một lời mời (status PENDING hoặc INVITE EXPIRED; thử Filter → Pending trước).
   → Kỳ vọng: View details / Resend invitation ("Resend in Ns" trong 1 phút chờ) / Cancel invitation — không có Reset Password / Unlock / Disable.
4. Mở menu trên dòng của chính admin đang đăng nhập.
   → Kỳ vọng: View details / Reset Password / Unlock — không có Disable, không có Enable.
**Teardown:** không có.
**Kỳ vọng tổng:** thao tác theo đúng trạng thái; không tự khoá mình.
**Ghi chú:** PASS 2026-11-02 (TC 12060606), thêm bước 3 theo flow mời qua link trong mail. Trước đây: PASS 2026-10-28.

#### PARTNER_UI_PARTNER_TEAM_007
**Mô tả:** Admin disable một member (bắt buộc lý do) rồi enable lại (lý do không bắt buộc); quyền đăng nhập của member đổi theo.
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới) — đăng nhập được. Tìm dòng của nó bằng Search.
**Các bước:**
1. ⋮ → Disable, để trống lý do.
   → Kỳ vọng: nút "Disable User" vẫn mờ.
2. Nhập lý do, xác nhận.
   → Kỳ vọng: dòng chuyển DEACTIVATED; "Active members" giảm 1.
3. Member đăng nhập.
   → Kỳ vọng: bị từ chối (4xx, "Account is not active…").
4. ⋮ → Enable không nhập lý do, xác nhận; member đăng nhập.
   → Kỳ vọng: "Enable User" bấm được khi không có lý do; dòng về ACTIVE; "Active members" về như ban đầu; đăng nhập 200.
**Teardown:** không có (TC tự enable lại member; TC sau dùng nó cũng reset lại).
**Kỳ vọng tổng:** disable/enable trên trang Team có hiệu lực ngay.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-28. Member bị disable đăng nhập nhận 400 "Account is not active. Contact your programme manager."

#### PARTNER_UI_PARTNER_TEAM_008
**Mô tả:** Admin reset mật khẩu của member: có bước xác nhận, rồi hiện mật khẩu tạm mới đúng 1 lần; mật khẩu cũ hết dùng được.
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới); đăng nhập bằng mật khẩu SA vừa đặt.
**Các bước:**
1. ⋮ → Reset Password → xác nhận.
   → Kỳ vọng: hộp thoại hiện mật khẩu tạm mới 1 lần ("Copy it now — it won't be shown again"); khác mật khẩu cũ.
2. Đăng nhập bằng mật khẩu cũ.
   → Kỳ vọng: bị từ chối (4xx).
3. Đăng nhập bằng mật khẩu mới.
   → Kỳ vọng: 200.
**Teardown:** không có (TC sau dùng member sẽ reset nó).
**Kỳ vọng tổng:** reset trao cho admin một mật khẩu mới dùng được và vô hiệu mật khẩu cũ.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-28.

#### PARTNER_UI_PARTNER_TEAM_009
**Mô tả:** Add member (Invite a User) từ chối dữ liệu sai — và cho admin biết lý do.
**Setup (điều kiện):** Như _004. Bước 3 soft-collect.
**Các bước:**
1. Mở Add member, bấm Send Invite khi mọi ô đều trống.
   → Kỳ vọng: không gửi request; ô Email báo là bắt buộc.
2. Email "not-an-email", bấm Send Invite.
   → Kỳ vọng: không gửi request; ô Email giải thích định dạng.
3. Một email đã là member (email của chính admin), bấm Send Invite.
   → Kỳ vọng: bị từ chối (4xx) VÀ có thông báo lỗi.
**Teardown:** không có.
**Kỳ vọng tổng:** không tạo member sai và admin luôn thấy lý do.
**Ghi chú:** PASS 2026-11-02 (TC 12060609): bước 3 trả 409 "This email cannot be invited." và dialog hiện "This email can't be invited." dưới ô Email kèm toast — đã close **BUG-UI-037**. Bước 3 cũ (mật khẩu tạm dưới 8 ký tự, **BUG-UI-036**) bị bỏ cùng ô mật khẩu (2026-11-01). Trước đây: FAIL 2026-10-28 vì hai trường hợp từ chối mà không báo gì.

#### PARTNER_UI_PARTNER_TEAM_010
**Mô tả:** Reset Password mở từ drawer chi tiết member chạy với MỘT lần bấm — hộp xác nhận phải nằm trên drawer (BUG-UI-038).
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới); đăng nhập được; tìm dòng bằng Search. Bước 2–3 soft-collect.
**Các bước:**
1. ⋮ → View details.
   → Kỳ vọng: drawer "Member" mở cho đúng member đó.
2. Menu ⋮ của chính drawer → Reset Password.
   → Kỳ vọng: nút "Reset Password" của hộp xác nhận là phần tử nằm trên cùng tại tâm của nó (không có gì — vd. overlay của drawer — che lên).
3. MỘT lần bấm chuột thật vào nút đó (bấm theo toạ độ, không dùng click của Playwright vì nó tự đợi phần tử bấm được và sẽ che mất lỗi overlay).
   → Kỳ vọng: hiện mật khẩu tạm một lần — không cần bấm lần 2.
4. Đăng nhập bằng mật khẩu cũ, rồi mật khẩu mới.
   → Kỳ vọng: cũ bị từ chối (4xx); mới 200.
**Teardown:** không có (TC sau dùng member sẽ reset nó).
**Kỳ vọng tổng:** thao tác trong drawer giống thao tác trên dòng — một lần bấm.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-28 trong automation (Chromium): drawer đóng trước khi hộp xác nhận mở, nên lỗi của **BUG-UI-038** (tái hiện tay trên Edge cùng ngày: hộp nằm dưới overlay của drawer, phải bấm 2 lần) KHÔNG tái hiện ở đây. TC này là lưới regression cho bug đó; điều kiện gây lỗi (cách mở drawer, tốc độ bấm, zoom OS/trình duyệt) vẫn đang thu thập.

#### PARTNER_UI_PARTNER_TEAM_011
**Mô tả:** Member không phải admin (Viewer) không quản lý được team.
**Setup (điều kiện):** Viewer cố định (`PARTNER_VIEWER_*`, member của partner Channel dùng chung) đăng nhập portal trên trình duyệt riêng (BLOCKED khi chưa cấu hình).
**Các bước:**
1. Mở /team.
   → Kỳ vọng: "Admin access required — Only partner admins can manage team members."
2. Tìm Add member và menu thao tác.
   → Kỳ vọng: Không có nút "Add member"; không có menu ⋮.
**Teardown:** Không có (member throwaway ở lại).
**Kỳ vọng tổng:** Chỉ admin mới quản lý được team.
**Ghi chú:** PASS 2026-11-02 trên Viewer cố định (trước đây dùng Viewer throwaway, cho tới khi flow mời chuyển sang kích hoạt qua mail). Thông báo hiện sau khi trang tự gọi API — page object đợi nó.

#### PARTNER_UI_PARTNER_TEAM_012
**Mô tả:** Admin unlock một member bị khoá ngay trên trang Team.
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới), rồi bị khoá do nhập sai mật khẩu (ngưỡng đo được, ≤ 8 — OQ-28); mật khẩu đúng bị từ chối khi đang khoá.
**Các bước:**
1. ⋮ → Unlock (không confirm).
   → Kỳ vọng: Toast "User lockouts cleared".
2. Member đăng nhập bằng mật khẩu đúng.
   → Kỳ vọng: 200.
**Teardown:** không có (TC sau dùng member sẽ unlock / reset nó).
**Kỳ vọng tổng:** Unlock gỡ khoá ngay — chứng minh bằng kết quả.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-29.

#### PARTNER_UI_PARTNER_TEAM_013
**Mô tả:** Add member với role tự chọn (Sales): gửi được lời mời và member hiện với đúng role đó, PENDING.
**Setup (điều kiện):** Admin Channel ở /team.
**Các bước:**
1. Add member: email mới + tên, Role = Sales, bấm Send Invite.
   → Kỳ vọng: Role là Sales; invite 2xx; toast "Invitation sent to <email> …".
2. Search member mới.
   → Kỳ vọng: có trong danh sách với role SALES, status PENDING.
**Teardown:** huỷ lời mời (SA API `…/cancel-invitation`).
**Kỳ vọng tổng:** đúng role đã chọn được áp dụng.
**Ghi chú:** PASS 2026-11-02 (TC 12060613) — viết lại theo flow mời qua link trong mail: admin không còn đặt mật khẩu, và lần đăng nhập đầu của member cần link kích hoạt trong hộp mail (test tay). Trước đây: PASS 2026-10-29. Combobox Role được mở bằng bàn phím (focus + Enter).

#### PARTNER_UI_PARTNER_TEAM_014
**Mô tả:** Sắp xếp theo cột đúng cả 2 chiều.
**Setup (điều kiện):** Admin Channel ở /team. Chỉ đọc.
**Các bước:**
1. Bấm MEMBER 2 lần.
   → Kỳ vọng: aria-sort ascending rồi descending; tên ở trang 1 xếp A→Z rồi Z→A (không phân biệt hoa thường).
2. Bấm EMAIL 2 lần.
   → Kỳ vọng: Tương tự với email.
**Teardown:** Không có.
**Kỳ vọng tổng:** Mọi cột sắp xếp đúng cả 2 chiều.
**Ghi chú:** PASS 2026-10-29. Trang sắp xếp theo localeCompare của trình duyệt (ICU): dấu câu trước số, số trước chữ — vd. "khoa.nguyen@…" đứng trước "khoa.nguyen1@…" — nên TC so theo đúng thứ tự đó, không theo thứ tự chuỗi thường. Sắp xếp làm ở client (không gọi API).

#### PARTNER_UI_PARTNER_TEAM_015
**Mô tả:** Phân trang: 20 dòng/trang, trang 2, Go to page, trang vượt quá số trang.
**Setup (điều kiện):** Admin Channel ở /team; partner có > 40 member. Chỉ đọc.
**Các bước:**
1. Đọc trang 1.
   → Kỳ vọng: "Showing 1 - 20 of N"; 20 dòng.
2. Mở trang 2.
   → Kỳ vọng: "21 - 40 of N"; không trùng member nào với trang 1.
3. Go to page 3.
   → Kỳ vọng: "41 - 60 of N" (hoặc tới N).
4. Go to page 99.
   → Kỳ vọng: Trang cuối: "… - N of N", số dòng = N − start + 1.
**Teardown:** Không có.
**Kỳ vọng tổng:** Phân trang phủ hết danh sách, không hở không trùng.
**Ghi chú:** PASS 2026-10-29. Phân trang làm ở client trên MỘT request limit=100 (xem TEAM_019). "Go to page" không ghi số trang lên URL.

#### PARTNER_UI_PARTNER_TEAM_016
**Mô tả:** Filter kết hợp (Status + Role) áp dụng cùng lúc và giữ nguyên sau khi reload.
**Setup (điều kiện):** Admin Channel ở /team. Chỉ đọc.
**Các bước:**
1. Filter Status = Active, rồi Role = Admin.
   → Kỳ vọng: Nút Filter hiện 2; URL có status=active & role=admin; mọi dòng đều ACTIVE và ADMIN.
2. Reload trang.
   → Kỳ vọng: Cùng URL, filter vẫn 2, cùng các dòng.
**Teardown:** Không có.
**Kỳ vọng tổng:** Filter kết hợp được và được giữ trên URL.
**Ghi chú:** PASS 2026-10-29. Ngay sau reload, view đã filter chớp empty state trước khi dữ liệu về — page object đợi request danh sách.

#### PARTNER_UI_PARTNER_TEAM_017
**Mô tả:** Drawer chi tiết member hiển thị đúng dữ liệu API trả về (deal, win rate, commission).
**Setup (điều kiện):** Admin Channel ở /team; dòng của chính admin (có deal). Chỉ đọc.
**Các bước:**
1. Mở drawer của admin; bắt 2 response deals và commissions mà drawer gọi.
   → Kỳ vọng: Bắt được cả 2 response; đọc được khối Deals của drawer.
2. So sánh.
   → Kỳ vọng: Deals = total của deals; won/closed = won / (won + lost); Total commission = tổng amountCents của commissions / 100.
**Teardown:** Không có.
**Kỳ vọng tổng:** Drawer hiển thị đúng dữ liệu.
**Ghi chú:** PASS 2026-10-29. Drawer gọi GET …/directory/users/{id}/deals và …/commissions (mỗi request limit=100).

#### PARTNER_UI_PARTNER_TEAM_018
**Mô tả:** Disable một member thì phiên đang mở của member đó bị đá ra ngay.
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới), đăng nhập trên trình duyệt riêng (dashboard); admin ở /team trên trình duyệt khác.
**Các bước:**
1. Admin disable member (có lý do).
   → Kỳ vọng: Dòng chuyển DEACTIVATED.
2. Member mở trang khác.
   → Kỳ vọng: Bị đưa về màn đăng nhập.
**Teardown:** Enable lại member (API SA).
**Kỳ vọng tổng:** Disable có hiệu lực cả với phiên đang mở.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-29 (cùng ngày từng BLOCKED 1 lần: 2 lần đăng nhập liên tiếp cùng tài khoản trong một cửa sổ TOTP 30 giây gửi trùng mã — page object đăng nhập portal giờ đợi cửa sổ mới khi cần).

#### PARTNER_UI_PARTNER_TEAM_019
**Mô tả:** Hơn 100 member: SA Members và trang Team của portal vẫn hiện đủ mọi người.
**Setup (điều kiện):** Partner channel dùng chung (86 user ngày 2026-11-02); admin của nó, ở trang Team trên portal, mời thêm bằng "Add member" cho tới 105 user (user đang chờ — không cần mật khẩu, không cần kích hoạt). Cả 2 trang tải member bằng MỘT request limit=100 rồi tự chia trang trên trình duyệt (probe 2026-10-29), nên team trên 100 là ca cho thấy có ai bị cắt hay không.
**Các bước:**
1. SA → partner dùng chung → Members.
   → Kỳ vọng: "Portal Users (N)" với N = tổng mới; N dòng; có lời mời MỚI NHẤT (SA sắp cũ → mới).
2. Reload trang Team trên portal.
   → Kỳ vọng: API list trả total = N và đủ N dòng; "Showing … of N"; trang cuối kết thúc ở N; search được member CŨ NHẤT (dòng đầu bên SA; portal sắp mới → cũ).
**Teardown:** huỷ mọi lời mời test đã gửi (SA API `…/cancel-invitation` — user bị xoá hẳn).
**Kỳ vọng tổng:** Không ai bị cắt mất khi vượt 100 ở cả 2 phía.
**Ghi chú:** FAIL 2026-11-02 (TC 12060619) — vẫn là **BUG-UI-039** (SA: "Portal Users (100)", 100 dòng, thiếu lời mời mới nhất) và **BUG-UI-040** (portal: API total 105 nhưng chỉ trả 100 dòng, "of 100", trang cuối kết thúc ở 100, không search được member cũ nhất). Đã gửi và huỷ 19 lời mời (đều 200). Thiết kế lại cùng ngày: setup cũ (partner tạm + admin riêng + 110 Viewer qua API SA) không chạy được nữa — admin phải kích hoạt bằng link trong mail (test tay) và mời từ SA đang bị 429; mời từ portal thì không. FAIL lần đầu 2026-10-29 với 111 user.

### UI · RESOURCES

**_001–_005 BLOCKED** (_006 — tỷ lệ + territory so với API — đã tự động hoá, bên dưới) — trang Resources có tồn tại nhưng nội dung KHÔNG khớp các TC (verified live 2026-07-29). `/resources` render view read-only **"Commission Rates + Assigned Territories"** (rate theo tier; regions được phép bán) — **không** có demo sandbox, không download marketing-resource, không generator pitch-deck co-branded, không ROI calculator (không có nút action nào). Trải nghiệm demo-sandbox / marketing-assets / pitch-deck / ROI-calculator mà các TC mô tả chưa implement trên build này (có thể bị gate ở tier cao hơn tier Select/Registered của partner test). Verify lại 2026-10-23: không đổi — `/resources` chỉ có Commission Rates (Referral 4% · Reseller 10% · Co-sell 7%, clawback 90 ngày) và Assigned Territories.
- PARTNER_UI_RESOURCES_001 — BLOCKED (demo sandbox reset: không có UI sandbox)
- PARTNER_UI_RESOURCES_002 — BLOCKED (sandbox weekly auto-reset toggle: không có UI sandbox)
- PARTNER_UI_RESOURCES_003 — BLOCKED (download marketing resource: không có UI marketing-assets)
- PARTNER_UI_RESOURCES_004 — BLOCKED (generate co-branded pitch deck: không có UI generator)
- PARTNER_UI_RESOURCES_005 — BLOCKED (ROI calculator → prospect PDF: không có UI calculator)

#### PARTNER_UI_RESOURCES_006
**Mô tả:** Trang Resources hiện tỷ lệ commission và territory được giao của partner đúng như `GET …/partner/portal/rates` và `…/portal/territories` trả về.
**Setup (điều kiện):** Channel partner mở /resources; ghi lại cả 2 response.
**Các bước:**
1. Bảng tỷ lệ có đủ 4 cột.
   → Kỳ vọng: Deal Type / Rate / Min ACV / Clawback Window.
2. Mỗi tỷ lệ một dòng, từng ô đúng như API.
   → Kỳ vọng: mỗi rate đang active một dòng (referral → Referral, reseller → Reseller, co_sell → Co-sell); Rate = rate × 100 %; Clawback Window = clawbackWindowDays days; Min ACV "—" khi minimumAcvCents bằng 0.
3. Assigned Territories khớp API.
   → Kỳ vọng: "No territories assigned…" khi API không trả territory nào, ngược lại liệt kê đủ.
**Kỳ vọng tổng:** partner đọc đúng tỷ lệ và territory thật của mình.
**Ghi chú:** PASSED 2026-10-30 (TC 12061006) — hạng Registered: Referral 5%, Reseller 10%, Co-sell 7%, clawback 90 ngày, không có mức tối thiểu; không có territory. TC Resources tự động đầu tiên (section RESOURCES = 10).
### UI · SA_PARTNER_MODULE

#### PARTNER_UI_SA_PARTNER_MODULE_001
**Mô tả:** Resolve conflict THEO partner, kèm lý do, thì quyết định được lưu và deal cạnh tranh bị reject (PRD §3 Scenario D, §5.2).
**Setup (điều kiện):** 2 partner tạm (seed active, xoá ở teardown) cùng đăng ký MỘT prospect; cả 2 deal do QA approver (ADMIN2) đăng ký, nên deal thứ 2 bị flag và user SA của UI không dính tới conflict. User SA của UI TỰ gán mình làm resolver của deal bị flag qua API (người đăng ký bị từ chối: 403 "You have an interest in this conflict"). Không đụng partner dùng chung.
**Các bước:**
1. Drawer của deal bị flag (Partners / Deals → dòng) hiện conflict cho người resolve.
   → Kỳ vọng: có "You resolve this conflict" và partner của deal cạnh tranh trong "Competing deals".
2. Resolve conflict → "Resolve for this partner" + lý do → Resolve Conflict.
   → Kỳ vọng: modal đóng.
3. Quyết định được lưu và deal cạnh tranh bị reject (API SA).
   → Kỳ vọng: deal bị flag có `conflictStatus` = `resolved_for_partner`; `conflictResolution.decision` / `reasoning` / `resolvedBy` = quyết định, đoạn lý do, user SA của UI; deal cạnh tranh `rejected`.
**Teardown:** deal còn registered thì reject; xoá các partner.
**Kỳ vọng tổng:** quyết định và lý do của SA được lưu, bên kia mất deal.
**Ghi chú:** PASSED 2026-10-23 (TC 12060501). "Thông báo cho các bên" không quan sát được — partner tạm không có inbox và staging không gửi mail; quyết định đã lưu là dữ liệu dùng để gửi thông báo. Modal resolve không truy được bằng role (tìm theo text). Trước đây BLOCKED (BUG-UI-005, đã fix 2026-08-10).

#### PARTNER_UI_SA_PARTNER_MODULE_002
**Mô tả:** Conflict đã resolve hiện prospect confirmation và lý do — bằng chứng cho quyết định (PRD §3 Scenario D). Resolve CHỐNG partner bị flag (nhánh còn lại so với _001).
**Setup (điều kiện):** 2 partner tạm (seed active, xoá ở teardown) cùng đăng ký MỘT prospect; cả 2 deal do QA approver (ADMIN2) đăng ký, nên deal thứ 2 bị flag và user SA của UI không dính tới conflict. User SA của UI TỰ gán mình làm resolver của deal bị flag qua API (người đăng ký bị từ chối: 403 "You have an interest in this conflict"). Không đụng partner dùng chung.
**Các bước:**
1. Resolve conflict → "Resolve against this partner" + lý do → Resolve Conflict.
   → Kỳ vọng: deal bị flag có `conflictStatus` = `resolved_against_partner`.
2. Drawer (mở lại) hiện quyết định và lý do.
   → Kỳ vọng: drawer có đoạn lý do và quyết định "resolved against".
3. Có prospect confirmation.
   → Kỳ vọng: drawer có thông tin xác nhận của prospect.
**Teardown:** deal còn registered thì reject; xoá các partner.
**Kỳ vọng tổng:** quyết định, lý do và xác nhận của prospect đều thấy được trên deal.
**Ghi chú:** FAILED 2026-10-23 (TC 12060502): bước 1–2 pass; bước 3 — không có prospect confirmation ở đâu cả, và modal Resolve Conflict không có ô để nhập (chỉ có 2 lựa chọn + ô lý do) — **BUG-UI-028**. Đoạn lý do cố ý tránh các từ mà bước kiểm tìm (bản nháp trước PASS oan bước 3 vì chính đoạn lý do).

#### PARTNER_UI_SA_PARTNER_MODULE_003
**Mô tả test:** Partner Directory phía SA load (stgsa SA Dashboard → Partners). Xác nhận directory render với breadcrumb + summary stat cards, filter Status/Tier + action "Onboard Partner", và table partner với đủ header cột. Read-only + empty-safe.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập super-admin (stgsa); mở `/partners` và chờ READY_MARKER "Partners" trong `<main>`.
**Các bước:**
1. Directory load với breadcrumb + summary cards.
   → Expected: breadcrumb "Directory" + 4 summary card (**Total Partners**, **Active**, **Pending Approval**, **Premier Tier**) hiển thị.
2. Filter controls + action Onboard hiển thị.
   → Expected: action **Onboard Partner** hiển thị; nút **Filter** mở popover có nhóm Quick Filter **Status** và **Tier**.
3. Table partner render (đủ header cột; có row khi có data).
   → Expected: table có đủ 8 header (PARTNER, TIER, TYPE, CONTACT, TOTAL ARR, OPEN DEALS, STATUS, JOINED); partner rows render khi có partner, ngược lại hiện empty-state "No Data Found".
**Expected (tổng):** SA Partner Directory load với summary, filters, và cấu trúc table partner (không phụ thuộc data).
**Ghi chú:** PASSED 2026-11-04 (TC 12060503). Từ 2026-11-03 Status và Tier là nhóm "Quick Filter" trong popover của nút "Filter" duy nhất (hiện "1 Filter" với mặc định Status = Active), không còn là nút riêng — bước 2 mở popover đó. PASSED — verified 2026-07-29 (TC 12060503). Test SA_PARTNER_MODULE đầu tiên — dựng nền surface phía SA (stgsa SA Dashboard, super-admin) qua `ShellPage` sẵn có + `PartnerDirectoryPage` mới. Chạy trên SA domain (`make_page`/`authenticated_page`), KHÔNG phải partner portal. Section config mới `PARTNER.ui.SA_PARTNER_MODULE = 5`. Empty-safe: verified cả 0 row (empty state) lẫn ≥1 partner row. Negative: N/A — directory load read-only. Idempotency: N/A. LƯU Ý: stgsa flap khi verify (login-fail + render-timeout 90s ở 2 lần trước) — pass sạch khi staging ổn; env flakiness, không phải lỗi test.
#### PARTNER_UI_SA_PARTNER_MODULE_004
**Mô tả:** SA tạo partner Pending cấu hình approval chain trên trang chi tiết: từ 1 người duyệt lên 2 trong hộp thoại "Configure approval". Picker chọn người duyệt không được đưa ra người tạo (BE từ chối chain có người tạo) hay người đã có trong chain. *Viết lại 2026-11-03: approval chain thay cho FSM 3 bước cố định của PRD B3 (SA Review → Legal Countersign → Final Approval) — quyết định team, `PRD_CHANGES_vi.md` D1.*
**Setup (điều kiện):** 3 tài khoản SA — người tạo (`TEST_EMAIL`), QA approver 1 (`ADMIN2_*`), QA approver 2 (`ADMIN3_*`); thiếu ADMIN2 + ADMIN3 → BLOCKED. Partner Pending tạm do người tạo tạo qua API, chain ghim 1 người duyệt = ADMIN2. Soft-delete sau khi chạy.
**Các bước:**
1. Người tạo mở chi tiết partner.
   → Kỳ vọng: status Pending; "0 / 1 approved"; chain có ADMIN2 ở Pending; có nút **Configure**.
2. Bấm **Configure**.
   → Kỳ vọng: hộp thoại "Configure approval" ghi record đang cần 1 người duyệt.
3. Đặt **Required approvers** = 2, mở picker của người duyệt 2.
   → Kỳ vọng: picker liệt kê user SA nhưng không có người tạo và không có ADMIN2 (đã là người duyệt 1).
4. Chọn ADMIN3 làm người duyệt 2, bấm **Apply**.
   → Kỳ vọng: "Result: 2 approver(s)"; request approval-config trả 2xx với `requiredApprovers` 2, `approvers` [ADMIN2, ADMIN3].
5. Tải lại trang chi tiết; đọc chain qua API.
   → Kỳ vọng: "0 / 2 approved", cả 2 người duyệt Pending trên UI; API `requiredApprovers` 2, `approvalChain` = [ADMIN2, ADMIN3] đều `pending`, status `pending`.
**Kỳ vọng tổng:** người tạo đặt được chain N người duyệt cho từng record, và chỉ chọn được user SA được phép duyệt.
**Ghi chú:** FAILED 2026-11-03/04 (TC 12060504) ở bước 3 — **BUG-UI-048** (Open, log 2026-11-04): ô chọn approver 2 vẫn cho chọn người tạo ("T Trang Le"). FAILED 2026-11-03 (TC 12060504) chỉ ở bước 3 — picker có người tạo ("T Trang Le trang.le@terralogic.com"); bước 4–5 pass. Probe 2026-11-03: picker (`<ul role=listbox>` gồm các `<span role=option>` "tên + email") chỉ tìm theo TÊN, và **có liệt kê người tạo** (Trang Le) — bước 3. Nút "Configure" biến mất khi đã có người duyệt quyết định. Negative: kiểm người tạo không được đưa ra (bước 3). Idempotency: N/A (cấu hình, không phải tạo mới).
#### PARTNER_UI_SA_PARTNER_MODULE_005
**Mô tả:** Chain 2 người duyệt, người thứ nhất duyệt trên UI — partner vẫn Pending cho đến khi người thứ hai duyệt. *Viết lại 2026-11-03 (trước là biến thể FSM "thiếu agreement" — `PRD_CHANGES_vi.md` D1).*
**Setup (điều kiện):** Như _004 (3 tài khoản SA). Partner Pending tạm, chain ghim 2 người duyệt = [ADMIN2, ADMIN3] qua API.
**Các bước:**
1. Người tạo mở chi tiết.
   → Kỳ vọng: "0 / 2 approved"; không có ⋮ **Partner actions** (người tạo không bao giờ là người duyệt).
2. ADMIN2 mở chi tiết → ⋮ → **Approve Partner**.
   → Kỳ vọng: menu có Approve Partner / Reject Partner; POST approve trả 2xx (1 click, không có hộp xác nhận).
3. ADMIN2 tải lại trang.
   → Kỳ vọng: "1 / 2 approved"; ADMIN2 Approved, ADMIN3 Pending; status vẫn Pending; ADMIN2 không còn ⋮.
4. Người tạo tải lại trang.
   → Kỳ vọng: "1 / 2 approved"; status Pending.
5. Đọc partner qua API; ADMIN2 duyệt lần nữa (API).
   → Kỳ vọng: status `pending`; decisions [approved, pending]; không có `approvedAt`; lần duyệt thứ hai trả 400 ("You have already approved this request").
**Kỳ vọng tổng:** partner chỉ được kích hoạt khi mọi người trong chain đã duyệt; một người không duyệt được 2 lần.
**Ghi chú:** PASSED 2026-11-03 (TC 12060505). Probe 2026-11-03 (API + UI). Negative: duyệt lại → 400 (bước 5); người tạo duyệt → 403 "You are not an approver on this request" (đã probe, thể hiện qua việc không có ⋮ ở bước 1).
#### PARTNER_UI_SA_PARTNER_MODULE_006
**Mô tả:** Người duyệt cuối trong chain 2 người duyệt trên UI — partner chuyển Active. *Viết lại 2026-11-03 (trước là bước FSM "Legal countersign → Final Approval" — `PRD_CHANGES_vi.md` D1).*
**Setup (điều kiện):** Như _004 (3 tài khoản SA). Partner Pending tạm, chain [ADMIN2, ADMIN3]; ADMIN2 duyệt qua API.
**Các bước:**
1. ADMIN3 mở chi tiết.
   → Kỳ vọng: "1 / 2 approved"; ⋮ có Approve Partner / Reject Partner.
2. ADMIN3 → ⋮ → **Approve Partner**.
   → Kỳ vọng: POST approve trả 2xx.
3. ADMIN3 tải lại trang; người tạo mở trang.
   → Kỳ vọng: status **Active**; "2 / 2 approved"; cả 2 người duyệt Approved — ở cả hai góc nhìn.
4. Đọc partner qua API.
   → Kỳ vọng: status `active`; decisions [approved, approved]; `approvedBy` = ADMIN3; có `approvedAt`.
**Kỳ vọng tổng:** lượt duyệt cuối của chain kích hoạt partner.
**Ghi chú:** PASSED 2026-11-03 (TC 12060506). Probe 2026-11-03 (API + UI). Reject bởi người duyệt đã có ở PARTNER_UI_SA_PARTNER_MODULE_017.
#### PARTNER_UI_SA_PARTNER_MODULE_007 — PASSED (was BUG-UI-005, fixed 2026-08-10)
**Mô tả test:** SA Deal Approval Queue (stgsa `/partners/deals`, PRD §5.2) render shell — filter **Deal Type** + **Conflicts only** và header table deal — rồi load deal không lỗi backend. (Trang đã redesign 2026-08-05: status giờ là chip `<span>` custom **All / Pending / Approved / In Progress / Won / Expired / Lost / Rejected**; tab cũ "All Deals / Pending Approval / Conflicts" không còn — readiness/assert dựa vào filter + header table ổn định, không dựa chip.)
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập super-admin (stgsa); mở `/partners/deals` và chờ filter **Deal Type** (queue shell) render.
**Các bước:**
1. Shell queue render — filter + header table deal.
   → Expected: popover **Filter** có nhóm Quick Filter **Deal Type** + **Conflict**; header **DEAL ID, DOMAIN, COMPANY, PARTNER, ESTIMATED ANNUAL, USD APPROXIMATE, DEAL TYPE, PLAN, STATUS, ACTIONS** (đổi tên từ ESTIMATED ACV + thêm USD APPROXIMATE, verify lại 2026-10-26). **(PASS.)**
2. Deal list load không server error (chờ deal-list fetch async settle trước khi assert).
   → Expected: không lỗi backend; deal rows load (partner có open deal). **(FAIL.)**
**Expected (tổng):** SA deal approval queue render và load được deal.
**Ghi chú:** PASSED 2026-11-04 (TC 12060507). Từ 2026-11-03 filter là các nhóm "Quick Filter" trong popover "Filter": Deal Type, và Conflict (No conflict / Flagged / Resolved for partner / Resolved against partner) thay cho toggle "Conflicts only". Điều kiện sẵn sàng giờ dựa vào nút Filter. PASSED — verify lại 2026-08-10 (TC 12060507, 15,3s; log: `CHECK deals load → OK (no server error)`). Trước đây FAILED có chủ đích (`be_gap`, **BUG-UI-005**, nay đã Closed): shell render được nhưng deal-list fetch trả "Server Error — Invalid id: 'pro-v1'" nên không có row nào. BE đã fix; marker `be_gap` đã gỡ và TC quay lại trong merge gate. **Mở khoá (cần kiểm lại):** `PARTNER_UI_SA_PARTNER_MODULE_001`, `PARTNER_UI_SA_PARTNER_MODULE_002` và `PARTNER_UI_MY_PIPELINE_030` đều nêu BUG-UI-005 là lý do bị chặn — lý do đó không còn, nên chúng là ứng viên để build, nhưng mỗi cái vẫn cần kiểm fixture riêng trước khi coi là hết chặn. Gap gốc, giữ lại để tra cứu: BE defect thật, `be_gap`, **BUG-UI-005** (re-verify 2026-08-05, TC 12060507). Shell render OK (filter + header 9 cột pass), nhưng deal-list fetch `GET /sa/deals?page=1&limit=20` trả **"Server Error — Invalid id: 'pro-v1'"** (plan-slug bị dùng chỗ cần Mongo `_id`) trong khi `GET /sa/deals/stats` (KPI counts) trả 200 — nên table hiện **"No Data Found"** dù counts khác 0. FE hiện lỗi dưới dạng **toast thoáng qua** (mắt thường dễ miss; thấy rõ ở DevTools → Network là call 400). Test **chờ deal-list settle** rồi mới assert nên bắt lỗi deterministic (bản cũ race async → có thể PASS oan). Assertion kết thúc "confirm with BE". Negative: N/A — view read-only. Idempotency: N/A. **Chặn (5 TC):** `PARTNER_UI_SA_PARTNER_MODULE_001`, `PARTNER_UI_SA_PARTNER_MODULE_002`, `PARTNER_UI_COMMISSIONS_003`, `PARTNER_UI_COMMISSIONS_010`, `PARTNER_UI_MY_PIPELINE_030` — tất cả đều chờ đúng defect BE này, nên fix **BUG-UI-005** sẽ mở khoá cả nhóm.

#### PARTNER_UI_SA_PARTNER_MODULE_008
**Mô tả:** SA duyệt deal co-sell → duyệt xong thì đồng hồ protection bắt đầu chạy (PRD §5.2).
**Setup (điều kiện):** 1 partner tạm (seed active, xoá ở teardown); 1 deal `co_sell` do QA approver đăng ký; approval chain của deal gán cho user SA của UI qua API.
**Các bước:**
1. Trước khi duyệt, protection của deal co-sell chưa chạy.
   → Kỳ vọng: drawer hiện deal Co-sell và Deal Protection "Starts on approval".
2. Approve Deal.
   → Kỳ vọng: dòng là APPROVED.
3. Duyệt xong thì protection bắt đầu chạy.
   → Kỳ vọng: drawer hiện "<N> days left of <N> d"; `protectionExpiresAt` = lúc duyệt + `protectionTotalDays` (±1 ngày).
**Teardown:** xoá partner.
**Kỳ vọng tổng:** duyệt deal co-sell thì protection bắt đầu.
**Ghi chú:** Sửa 2026-11-05: bỏ bước "SA gán được BlazeUp rep" — PO (Renil) dừng phần gán người BlazeUp vào deal co-sell để chia doanh thu; type co-sell và flow vẫn giữ (BUG-UI-029 đã đóng). Trước đó FAILED 2026-10-23 (TC 12060508) chỉ ở bước đó — drawer không có control gán rep ("Reassign" duy nhất là của mark-won approver) — **BUG-UI-029**. Bước 1, 3, 4 pass: "Starts on approval" → APPROVED → "60 days left of 60 d · Until 22 Dec 2026", `protectionExpiresAt` = lúc duyệt + 60 ngày. Soft-collect.

#### PARTNER_UI_SA_PARTNER_MODULE_009
**Mô tả test:** SA → Partners → Commission → Rate Table: ma trận Commission Rate Matrix hiện đúng rate đang dùng của mọi tier × loại deal; mỗi ô sửa tại chỗ (✕ huỷ, giá trị ngoài khoảng bị từ chối) và Save lưu rate mới cho ĐÚNG loại deal đó, giữ rate cũ ở `previousRate`. Rate gốc được trả lại.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI trên stgsa. Đọc rate `select × co_sell` qua API (`GET /v1/sa/rate-table`) — tổ hợp ít deal dùng; trả lại trong finally.
**Các bước:**
1. Ma trận hiện đúng mọi rate tier × loại deal của API.
   → Expected: mỗi ô hiện `rate` của API dạng "<n>.0%".
2. Ô sửa tại chỗ; ✕ huỷ, không lưu gì.
   → Expected: bấm Select × Co-Sell thì ô thành ô nhập số với % hiện tại; ✕ đóng lại; rate API không đổi.
3. Rate ngoài khoảng (150 %) bị từ chối.
   → Expected: rate API không đổi.
4. Rate hợp lệ → lưu cho đúng loại deal; rate cũ ở previousRate.
   → Expected: Save gửi `POST /v1/sa/rate-table` với `dealType=co_sell`, `commissionType=co_sell`; rate API = giá trị mới; `previousRate.rate` = giá trị cũ; ô hiện giá trị mới.
**Teardown:** trả rate lại qua API; nếu lần lưu sai tạo ra dòng lạc `(select, co_sell, <commissionType khác>)` thì đưa nó về rate đang dùng (dòng rate không xoá được).
**Expected (tổng):** SA đổi được 1 rate trên ma trận, và chỉ rate đó đổi.
**Ghi chú:** PASSED 27/11/2026 (run_20261127_105736), đủ 4 bước — BUG-UI-056 CLOSE. Tiêu đề cột Reseller giờ là "RESELLER (WHOLESALE DISCOUNT)"; page object nhận cột theo nhãn đứng đầu. Trước đó (FAILED — BUG-UI-056): FAILED 2026-11-06 (TC 12060509, run_20261106_195804) ở bước 4: Save ở cột **Co-Sell** gửi `commissionType: "referral"` — BE tạo MỚI dòng `(select, co_sell, referral)` (rate table từ 12 thành 13 dòng) thay vì cập nhật `(select, co_sell, co_sell)` (vẫn 9 %), trong khi ô hiện 10 % như đã nhập. Bước 1–3 pass; bước 1 và 3 soft-collect. Đổi phạm vi ngày 2026-11-06 từ bảng NN/EN/EE có version của PRD (v1 không còn band); trước đó BLOCKED (chưa deploy màn cấu hình) cho tới khi có tab Rate Table. SPIFF (_010) vẫn chưa có trên UI.

#### PARTNER_UI_SA_PARTNER_MODULE_010 — BLOCKED (UI config chưa deploy)
**Ở đâu:** stgsa → Partners → Commission → (Commission configuration → SPIFF Program). **Design:** PN020 (section SPIFF), ready-for-dev.
**Intent:** Tạo SPIFF bonus programme (name, bonus %, regions, tiers, valid dates) → hiện trong Active SPIFF Programmes; phản ánh vào commission projection của partner.
**Lý do block:** Giống _009 — cấu hình SPIFF nằm trong cùng view Commission configuration, chưa deploy trên staging. Unblock khi FE deploy.
#### PARTNER_UI_SA_PARTNER_MODULE_011 — PASSED
**Mô tả test:** SA Partner Programme Analytics dashboard (stgsa `/partners/analytics`, PRD §7) — funnel + KPI + tier-distribution + top-partners render và load không lỗi backend.
**Chuẩn bị (điều kiện tiên quyết):** Đăng nhập super-admin (stgsa); mở `/partners/analytics` và chờ section "Deal Funnel".
**Các bước:**
1. KPI cards + Deal Funnel stages render.
   → Expected: Total Partners, Total ARR, Avg Deal Size, Win Rate, Pending Payouts, Clawback Exposure + funnel Registered/Approved/Closed/Won ("In Progress" đổi thành "Closed" ngày 2026-10-22). **(PASS.)**
2. Section Tier Distribution + Top Partners render.
   → Expected: Deal Funnel, Tier Distribution, Top Partners by ARR hiển thị. **(PASS.)**
3. Data analytics load không server error.
   → Expected: không lỗi backend. **(PASS.)**
**Expected (tổng):** Dashboard analytics hiện funnel + KPIs + sections với data đã load.
**Ghi chú:** PASSED — verify lại 2026-10-01 (TC 12060511): data load không còn server error; **BUG-UI-006 đã fix**, đã bỏ `be_gap` (TC quay lại merge gate). Lịch sử: tới 2026-07-29 dashboard shell render (KPIs + funnel + tier distribution + top-partners đều pass), nhưng 1 query analytics phân trang fail với **"Server Error — Invalid pagination: limit must not exceed 100"** (defect backend: frontend request page size > 100 bị API từ chối). Deterministic. Assertion fail với "confirm with BE". Lưu ý: KPI set live khác plan một chút (Approval Rate / Avg Deal Velocity / line-item commission chi tiết không render) — test assert đúng cái UI render. Negative: N/A — dashboard read-only. Idempotency: N/A.
#### PARTNER_UI_SA_PARTNER_MODULE_012
**Mô tả:** SA gán territory EXCLUSIVE có ngày hiệu lực cho một partner ở stgsa → Partners → Territory → "New Territory" (dialog "Assign Territory"): form trống bị từ chối theo từng ô, gán xong được lưu kèm ngày, hiện trong bảng, hiện ở chi tiết partner, và xoá được.
**Setup (điều kiện):** Một partner Active tạm tạo qua API (QA approver duyệt); super-admin ở `/partners/territory`.
**Các bước:**
1. Trang Territory hiện các card, bảng và nút New Territory.
   → Kỳ vọng: card Total Territories / Exclusive / Preferred / Countries Covered; cột PARTNER / LABEL / COUNTRIES / VERTICALS / EXCLUSIVITY / DATE RANGE.
2. New Territory → bấm submit khi form trống.
   → Kỳ vọng: không gửi request; "Required" dưới Partner và Label; "Select at least one country".
3. Chọn partner + label riêng + Vietnam + Exclusive + Start = Tomorrow + End = ngày 15 của 2 tháng sau → New Territory.
   → Kỳ vọng: `POST /v1/sa/territories` 2xx với partnerId, countries ["VN"], exclusivityType exclusive, exclusivityStartDate < exclusivityEndDate; toast "Territory assigned successfully".
4. Dòng trong bảng và các card phản ánh việc gán.
   → Kỳ vọng: dòng có PARTNER = partner đó, COUNTRIES VN, EXCLUSIVITY Exclusive, DATE RANGE đủ hai ngày; Total Territories và Exclusive đều +1.
5. Dữ liệu lưu đúng như đã gửi.
   → Kỳ vọng: `GET /v1/sa/territories?partnerId=` trả về label đó với exclusive, ["VN"] và đúng ngày bắt đầu / kết thúc.
6. Chi tiết partner liệt kê territory.
   → Kỳ vọng: "Territory Assignments" hiện "EXCLUSIVE · <LABEL>" (card tải sau trang — có poll).
7. Bấm Remove territory trên dòng.
   → Kỳ vọng: DELETE 2xx; dòng biến mất; Total Territories về lại giá trị ở bước 1.
**Teardown:** xoá mọi territory của partner (API); partner bị soft delete.
**Kỳ vọng tổng:** gán được territory exclusive có ngày hiệu lực, xem được và xoá được.
**Ghi chú:** PASS 2026-11-03 (TC 12060512). Trang Territory giờ đã deploy (tới 2026-10-23 vẫn trả "Invalid id: 'territory'"). Không assert: gán EXCLUSIVE thứ hai trùng nước có bị chặn không — PRD §5.4 chỉ định nghĩa exclusive cho việc chia deal. Ghi nhận: sau khi submit form trống, chữ "Required" vẫn còn dưới Partner dù đã chọn partner — **BUG-UI-052**. Các picker là popover Radix: ngay sau khi một popover đóng, lần bấm đầu vào trigger kế tiếp chỉ đóng popover cũ — page object chờ popover cũ biến mất và bấm lại 1 lần; ô Exclusivity mở bằng bàn phím.
#### PARTNER_UI_SA_PARTNER_MODULE_013 — PASSED
**Mô tả:** Trang Partner Detail phía SA (stgsa `/partners/<id>`) load đầy đủ chrome — các tab Overview / Deals / Commission / Members, section Tier & Performance + Territory Assignments, thông tin partner (id + type + tier) và control Partner-actions.
**Setup (điều kiện):** Login super-admin (stgsa); tự tạo 1 partner tạm qua **Onboard Partner** (danh sách Directory không ổn định trên staging), ghim approval chain qua API = 1 approver là QA approver (thêm 2026-10-22: cấu hình toàn cục cho Partner đang là 0 nên partner tạo qua UI có chain TẮT và người tạo thấy ⋮), rồi mở detail.
**Test Steps:**
1. Các tab của detail render.
   → Expected: tab **Overview**, **Deals**, **Commission**, **Members** hiển thị (Radix `role="tab"`). **(PASS.)**
2. Section Overview + thông tin partner render.
   → Expected: section **Tier & Performance** + **Territory Assignments** + tên công ty + type **Channel** + id **PAR-…** hiển thị. **(PASS.)**
3. Header của partner Pending khi người xem không phải người được assign duyệt.
   → Expected: khối **Approval chain** hiện **"0 / N approved"** (N ≥ 1), và nút kebab **Partner actions** (⋮) **không** hiện. **(PASS.)**
**Expected (tổng):** Partner Detail load với tabs, sections, thông tin partner, và — với partner Pending — khối approval chain thay cho menu actions.
**Note:** PASSED — verify lại 2026-10-15 (TC 12060513). Bước 3 đổi theo thiết kế approval chain: menu ⋮ **Partner actions** được giới hạn — partner **Active** thì hiện cho Super Admin, partner **Pending** thì chỉ hiện cho SA được assign duyệt. Test đăng nhập bằng admin tạo partner, mà chain không bao giờ cho người tạo làm người duyệt, nên partner Pending hiện khối Approval chain và không có ⋮. Đến 2026-10-14 bước 3 vẫn chờ ⋮ (luồng cũ "⋮ → Approve") nên fail. Verify trước đó 2026-07-31. Check load read-only (an toàn khi rỗng). Negative: N/A — chỉ load read-only. Idempotency: N/A. **Cleanup:** đã đăng ký — partner tạm được xoá qua SA API ở teardown — nhưng hiện **chưa có tác dụng**: `DELETE /v1/sa/partners/{id}` chỉ soft-delete (**BUG-API-022**), nên mỗi lần chạy vẫn để lại partner trên staging (log `CLEANUP LEAK`).
#### PARTNER_UI_SA_PARTNER_MODULE_014
**Mô tả:** Từ trang Partner Detail phía SA → tab **Members**, SA mời 1 portal user (member) vào partner đang active; user mới xuất hiện trong danh sách Portal Users với status **Pending** cho tới khi tự kích hoạt bằng link trong mail.
**Setup (điều kiện):** Login super-admin (stgsa); tạo sẵn 1 partner tạm ở trạng thái **Active** qua API — admin tạo, QA approver (ADMIN2) duyệt — rồi mở nó trong Directory (Status = Active) và vào tab Members.
**Test Steps:**
1. Tab Members hiện danh sách Portal Users (rỗng).
   → Expected: heading **Portal Users** + control **Add User** / **Add First User**; empty-state "No portal users yet". **(PASS.)**
2. Mời một portal user (First / Last / Email / Role qua **Invite Portal User** → **Send Invitation**; không có mật khẩu — user tự đặt từ link một lần trong mail).
   → Kỳ vọng: toast **"Invitation sent to <email>. The link expires in 3 days."**
3. User mới hiện thành dòng Pending.
   → Kỳ vọng: dòng của user mới có email + role **Viewer** + trạng thái **Pending** ("Invited … · Expires in 3 days", Resend / Cancel invitation); tiêu đề là **Portal Users (1)**.
**Expected (tổng):** SA thêm được portal user cho partner; user hiện Active trong danh sách Portal Users.
**Note:** PASS 2026-11-30 (TC 12060514, run_20261130_173730). Cập nhật 2026-11-02 theo flow mời KYB/KYC: form là "Invite Portal User" (không có mật khẩu), user mới ở Pending cho tới khi tự kích hoạt từ mail; chưa chạy lại (lời mời đang bị giới hạn, 429). Trước đây: PASSED — verify lại 2026-10-15 (TC 12060514). Setup trước đây Approve partner trên UI (⋮ → Approve); từ khi có approval chain, thao tác này chỉ hiện cho người được assign duyệt, mà admin tạo partner không bao giờ được assign, nên setup bị timeout (BUG-UI-013, close 2026-10-15 — not a bug). Việc duyệt chỉ là điều kiện tiên quyết, nên giờ đi qua API bằng QA approver. Verify trước đó 2026-08-03. Password của user tạm (staging) được sinh ngẫu nhiên và **không log**. **Phạm vi:** tab Members chỉ có **Add User** (tạo) + action **Reset Password** trên từng row — **KHÔNG có** control member deactivate / reactivate / suspend / remove nào trên build này (verify live 2026-08-03: full HTML row + hover + quét keyword), nên phần deactivate/reactivate của intent gốc _014 **không tự động hóa được** (UI chưa có). Khi control đó lên, mở rộng thêm cho TC này. Negative: N/A — happy-path add (validate form là TC riêng). Idempotency: N/A — mỗi lần add tạo user khác nhau (email unique). **Cleanup:** đã đăng ký — partner tạm được xoá qua SA API ở teardown — nhưng hiện **chưa có tác dụng**: `DELETE /v1/sa/partners/{id}` chỉ soft-delete (**BUG-API-022**), nên mỗi lần chạy vẫn để lại partner trên staging (log `CLEANUP LEAK`).
#### PARTNER_UI_SA_PARTNER_MODULE_015 — PASSED
**Mô tả:** Từ trang Partner Detail phía SA, suspend một partner đang Active qua **Partner actions → Deactivate**. Kỳ vọng: partner chuyển khỏi Active (Suspended/Inactive) và mất quyền truy cập portal.
**Setup (điều kiện):** Login super-admin (stgsa); tạo sẵn 1 partner tạm ở trạng thái **Active** qua API — admin tạo, QA approver (ADMIN2) duyệt — rồi mở nó trong Directory (Status = Active). Badge phải là Active.
**Test Steps:**
1. Deactivate (suspend) partner đang active — Partner actions → Deactivate → nhập **Reason** (bắt buộc) trong dialog "Deactivate Partner" → confirm.
   → Expected: request thành công (dialog đóng, không có banner "Failed to deactivate partner").
2. Partner bị suspend, không có lỗi.
   → Expected: không có banner lỗi; badge status chuyển sang Suspended/Inactive (poll — badge refetch sau vài giây).
**Expected (tổng):** SA suspend được partner Active từ UI; partner mất quyền truy cập portal.
**Note:** PASSED — verify lại 2026-10-15 (TC 12060515). Bước Approve trên UI của setup (⋮ → Approve trên partner Pending) không còn với admin tạo partner kể từ khi có approval chain (BUG-UI-013, close 2026-10-15 — not a bug); partner giờ được duyệt qua API bằng QA approver. Với partner Active, ⋮ hiện cho Super Admin nên Deactivate vẫn được kiểm trên UI. Verify trước đó 2026-09-30. **BUG-UI-008 đã được FE fix:** dialog Deactivate giờ có ô Reason bắt buộc (nút Deactivate disabled tới khi nhập) và request thành công. Cũng cập nhật 2026-09-30: Directory giờ mặc định **Status = Active**, nên partner vừa onboard (Pending) được tìm bằng cách chuyển filter Status sang Pending trước. Lịch sử: tới 2026-07-31 dialog không có ô reason và BE reject ("reason should not be empty"). Gỡ chặn _016 (reactivate). Negative: N/A (1 action chuyển state). Idempotency: N/A. **Cleanup:** đã đăng ký (xoá qua SA API ở teardown) nhưng vẫn chỉ soft-delete (**BUG-API-022**, log `CLEANUP LEAK`).
#### PARTNER_UI_SA_PARTNER_MODULE_016
**Mô tả:** Từ trang Partner Detail phía SA, reactivate một partner đang **Suspended** qua **Partner actions → Reactivate**, partner trở lại Active.
**Setup (điều kiện):** 1 partner tạm seed Active (API, QA approver), rồi suspend qua API (deactivate kèm lý do — suspend qua UI là việc của _015); mở trang chi tiết với filter Directory = Suspended.
**Các bước:**
1. Partner actions → Reactivate.
   → Kỳ vọng: có thao tác này; confirm xong không có banner lỗi.
2. Partner Active trở lại.
   → Kỳ vọng: badge Active; status API `active`.
**Teardown:** xoá partner.
**Kỳ vọng tổng:** SA kích hoạt lại được partner bị suspend ngay trên UI.
**Ghi chú:** PASSED 2026-11-04 (TC 12060516): Partner actions → Reactivate có trên partner Suspended và đưa partner về Active (badge + API) — BUG-UI-033 không còn tái hiện (đã close 2026-11-04). FAILED 2026-10-23 (TC 12060516) ở bước 1: trang chi tiết partner Suspended **không có nút Partner actions (⋮) nào**, nên UI không có Reactivate — **BUG-UI-033** (spec sa-partners-api có `/deactivate` nhưng không có route reactivate). Trước đây BLOCKED (điều kiện Suspended phụ thuộc BUG-UI-008, nay đã đóng).
#### PARTNER_UI_SA_PARTNER_MODULE_017
**Mô tả:** Approver ĐƯỢC GÁN từ chối hồ sơ partner đang Pending kèm lý do: partner chuyển sang Rejected, lý do được hiển thị và lưu lại, và không còn thao tác nào nữa. Admin tạo partner không bao giờ thấy Reject.
**Setup (điều kiện):** Một partner Pending tạm (API) có approval chain ghim cho QA approver (ADMIN2); hai trình duyệt stgsa — admin tạo partner và ADMIN2 (BLOCKED khi chưa cấu hình ADMIN2).
**Các bước:**
1. Admin tạo partner mở partner.
   → Kỳ vọng: status Pending; không có menu "Partner actions".
2. Approver được gán mở partner.
   → Kỳ vọng: Partner actions = Approve Partner / Reject Partner.
3. Reject Partner → dialog xác nhận → Cancel.
   → Kỳ vọng: dialog nêu tên partner và nói một lần reject là kết thúc hồ sơ; Cancel không gửi request reject; status vẫn Pending.
4. Reject Partner → nhập lý do vào "Review notes" → Reject.
   → Kỳ vọng: `POST …/partners/:id/reject` 2xx với `reviewNotes` = lý do; toast "Partner rejected"; badge Rejected; banner "This application was rejected" kèm lý do.
5. Việc từ chối được lưu.
   → Kỳ vọng: API `status` rejected, `rejectionReason` = lý do, `rejectedBy` = approver.
6. Approver mở lại partner đã reject.
   → Kỳ vọng: không còn Partner actions — không duyệt, không reject lại được.
**Teardown:** partner bị soft delete.
**Kỳ vọng tổng:** chỉ approver được gán mới reject được, quyết định là cuối cùng và lý do được giữ lại.
**Ghi chú:** PASS 2026-11-03 (TC 12060517). Ít nhất tới 2026-08-03 chưa có nút Reject (menu chỉ có "Approve Partner"). Lý do là TUỲ CHỌN trên UI ("Review notes (optional)…"): reject để trống gửi `{}` và vẫn reject được (probe 2026-11-03) — **BUG-UI-053**; không assert, ca được test là "kèm lý do" theo plan.
#### PARTNER_UI_SA_PARTNER_MODULE_018
**Mô tả:** SA gửi lại lời mời của portal user từ Partner Detail → Members ("Resend invitation"): nút bị khoá trong 60 giây chờ, dialog xác nhận cảnh báo link cũ sẽ hết hiệu lực, lời mời được gửi lại và gia hạn.
**Setup (điều kiện):** Một lời mời MỚI trên partner Channel dùng chung, do admin của nó gửi qua API portal (`PARTNER_CHANNEL_*`; mời từ SA đang bị giới hạn); super-admin ở tab Members của partner đó.
**Các bước:**
1. Đọc dòng của lời mời mới.
   → Kỳ vọng: status Pending; hiện "Resend in Ns" và BỊ KHOÁ; "Cancel invitation" bấm được.
2. Chờ hết thời gian chờ; Resend invitation → dialog xác nhận → Cancel.
   → Kỳ vọng: "Resend invitation" bấm được trong vòng 90 giây; dialog nói sẽ gửi link mới và link cũ hết hiệu lực; Cancel không gửi request resend.
3. Resend invitation → Resend.
   → Kỳ vọng: `POST /v1/sa/partner-users/:id/resend-invitation` 2xx; toast "New invitation sent to <email>."; vẫn Pending; nút quay lại "Resend in Ns", bị khoá.
4. Đọc user qua API.
   → Kỳ vọng: `status` pending_activation; `invitationExpiresAt` muộn hơn của lời mời đầu.
**Teardown:** huỷ lời mời (`POST /v1/sa/partner-users/:id/cancel-invitation`).
**Kỳ vọng tổng:** SA gia hạn được lời mời, có thời gian chờ chống spam và cảnh báo rõ ràng.
**Ghi chú:** PASS 2026-11-04 (TC 12060518). Ca trong plan là lời mời ĐÃ HẾT HẠN, mà lời mời chỉ hết hạn sau 72 giờ — theo quyết định của team (2026-11-04) mỗi run tự mời một user mới rồi gửi lại lời mời đó; dòng lời mời hết hạn cũng có đúng nút "Resend invitation" (probe 2026-11-02). Resend còn bị giới hạn 5 lần / 24 giờ cho mỗi lời mời (BE `decideResend`); mỗi run chỉ dùng 1 lần.
#### PARTNER_UI_SA_PARTNER_MODULE_019 — BLOCKED (candidate; UI review hồ sơ chưa deploy)
**Candidate TC** (chưa có trong plan). **Design:** PN027 — Request additional information from applicant.
**Intent:** Từ màn review hồ sơ partner phía SA, yêu cầu applicant Pending bổ sung thông tin → application vào state "info requested" và applicant được nhắc.
**Lý do block:** Không có control **Request info / Additional information / More info** trên build này (verify live 2026-08-03). Giống _017, menu actions của partner Pending chỉ có "Approve Partner" và quét keyword toàn trang không thấy wording request-info. Cùng thuộc UI review hồ sơ (FSM) chưa deploy. Unblock khi UI review (có Request-info) lên.
#### PARTNER_UI_SA_PARTNER_MODULE_020
**Mô tả:** Ở SA Partner Detail → Members, dòng của mỗi user chỉ có các nút hợp với trạng thái.
**Setup (điều kiện):** Tab Members của partner channel dùng chung (chỉ đọc — ở đó có sẵn user Active, Suspended và user đang được mời).
**Các bước:**
1. Đọc dòng của user Active đầu tiên.
   → Kỳ vọng: nút Reset Password / Unlock / Disable.
2. Đọc dòng của user Suspended đầu tiên.
   → Kỳ vọng: chỉ có nút Enable.
3. Đọc dòng của lời mời đầu tiên (status Pending hoặc Invite expired).
   → Kỳ vọng: nút Resend invitation ("Resend in Ns" trong lúc chờ) / Cancel invitation.
**Teardown:** không có.
**Kỳ vọng tổng:** tài khoản bị disable chỉ có thể được enable lại; lời mời chỉ có thể gửi lại hoặc huỷ.
**Ghi chú:** PASS 2026-11-02 (TC 12060520) — chuyển sang partner dùng chung: từ flow mời KYB/KYC, member mới ở Pending cho tới khi tự kích hoạt bằng link trong mail, và user Pending không disable được (409), nên không còn tạo được partner tạm có sẵn 1 user Active + 1 user Suspended. Thêm bước 3. Trước đây: PASS 2026-10-28.

#### PARTNER_UI_SA_PARTNER_MODULE_021
**Mô tả:** SA disable một portal user (bắt buộc lý do) rồi enable lại (lý do không bắt buộc); quyền đăng nhập của user và trang Team của partner đổi theo.
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới) — đăng nhập được; SA mở tab Members của partner đó. Hai trình duyệt (SA + admin portal).
**Các bước:**
1. Disable, để trống lý do.
   → Kỳ vọng: nút xác nhận "Disable" vẫn mờ.
2. Nhập lý do, xác nhận; user đăng nhập.
   → Kỳ vọng: status trên SA là Suspended; đăng nhập bị từ chối (4xx).
3. Trang Team của admin portal, search user đó.
   → Kỳ vọng: DEACTIVATED (cách portal gọi cùng trạng thái — đã chấp nhận).
4. Enable không nhập lý do, xác nhận; user đăng nhập.
   → Kỳ vọng: "Enable" bấm được khi không có lý do; status SA là Active; đăng nhập 200.
**Teardown:** không có (TC tự enable lại member).
**Kỳ vọng tổng:** SA disable/enable có hiệu lực ngay ở cả 2 phía.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-28.

#### PARTNER_UI_SA_PARTNER_MODULE_022
**Mô tả:** SA unlock một portal user bị khoá vì nhập sai mật khẩu.
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới) — đăng nhập được; SA ở tab Members của partner Channel.
**Các bước:**
1. Nhập sai mật khẩu tới khi login trả "too many failed…" (ngưỡng đo được, ≤ 8 — OQ-28); rồi nhập mật khẩu đúng.
   → Kỳ vọng: bị khoá; mật khẩu đúng cũng bị từ chối.
2. SA bấm Unlock trên dòng của user (chạy ngay, không confirm — đã chấp nhận).
   → Kỳ vọng: dòng vẫn là Active.
3. Nhập mật khẩu đúng.
   → Kỳ vọng: 200.
**Teardown:** không có (TC sau dùng member sẽ reset nó).
**Kỳ vọng tổng:** Unlock gỡ khoá ngay — chứng minh bằng kết quả, vì Unlock trên user không bị khoá cũng "thành công".
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-28. Click trả về trước khi request unlock xong — login ngay 80 ms sau click vẫn còn bị khoá — nên page object đợi response `/unlock` rồi test mới đăng nhập.

#### PARTNER_UI_SA_PARTNER_MODULE_023
**Mô tả:** Form "Invite Portal User" của SA từ chối input sai kèm lý do hiển thị, và giữ role đã chọn.
**Setup (điều kiện):** Một partner Active throwaway có 1 user đã mời (đang chờ, qua API); SA ở tab Members.
**Các bước:**
1. Send Invitation khi mọi ô đều trống.
   → Kỳ vọng: "Required" hiện ngay dưới các ô; không gửi request.
2. Email sai định dạng.
   → Kỳ vọng: 400 chỉ với MỘT lần bấm; hiện "email must be an email" (trong form từ 2026-11-04, trước là toast).
3. Email đã là user.
   → Kỳ vọng: 409; hiện lý do "This email can't be invited." (từ 2026-11-04 không còn nói user đã tồn tại).
4. User hợp lệ với Role = Finance.
   → Kỳ vọng: hiện với role Finance, trạng thái Pending.
**Teardown:** Xoá partner (soft delete).
**Kỳ vọng tổng:** SA luôn được báo vì sao user không được mời.
**Ghi chú:** FAILED 2026-11-30 (TC 12060523, run_20261130_173730) chỉ ở bước 2 — BUG-UI-049 (vẫn open): sau lần submit form trống, cú click Send Invitation đầu tiên không gửi gì; bước 1, 3, 4 pass. FAILED 2026-11-04 (TC 12060523, run_20261104_150305), chỉ ở bước 2 — **BUG-UI-049** (Open, log 2026-11-04): sau lần gửi form rỗng ở bước 1, lần bấm Send Invitation ĐẦU TIÊN trên form đã điền chỉ xoá dòng "Required" và không gửi gì — không request, không thông báo; bấm lần hai mới gửi (probe 2026-11-04 với email hợp lệ: lần 1 không request, lần 2 → 201). Nếu không gửi form rỗng trước thì một lần bấm là gửi (400 + lý do trong form). Bước 3–4 pass. Viết lại 2026-11-02 theo flow mời KYB/KYC (dev): form bỏ ô mật khẩu (user tự đặt từ link trong mail), nên bỏ ca "mật khẩu dưới 8 ký tự" và bước "đăng nhập được" — lần đăng nhập đầu của member mới là test tay. Trước đây: PASS 2026-10-29. Escape không đóng được form — TC reload trước ca hợp lệ. Chưa chạy lại: staging đang giới hạn số lời mời (429 invite_rate_limited, 2026-11-02).

#### PARTNER_UI_SA_PARTNER_MODULE_024
**Mô tả:** SA reset mật khẩu của portal user ở tab Members.
**Setup (điều kiện):** Member test Viewer cố định của partner Channel (`test_members.channel`, config/blazeup/config.yaml), SA reset trước (enable → unlock → mật khẩu tạm mới) — đăng nhập được; SA ở tab Members của partner Channel.
**Các bước:**
1. Reset Password (chạy ngay — không confirm, đã chấp nhận).
   → Kỳ vọng: Panel hiện mật khẩu mới (khác mật khẩu cũ).
2. Đăng nhập bằng mật khẩu cũ.
   → Kỳ vọng: Bị từ chối (4xx).
3. Đăng nhập bằng mật khẩu mới.
   → Kỳ vọng: 200.
**Teardown:** không có (TC sau dùng member sẽ reset nó).
**Kỳ vọng tổng:** SA reset trao một mật khẩu mới dùng được.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASS 2026-10-29.

#### PARTNER_UI_SA_PARTNER_MODULE_025
**Mô tả:** Ở stgsa → Partners → Territory → "New Territory", territory có End Date trước Start Date phải bị từ chối, không lưu gì (PRD §5.4 + data model `effectiveFrom / effectiveTo`).
**Setup (điều kiện):** Một partner Active tạm (API, QA approver); territory của partner bị xoá sau khi chạy.
**Các bước:**
1. Điền form: partner, label riêng, Andorra, Start = ngày 15 của 2 tháng sau, End = Tomorrow.
   → Kỳ vọng: form nhận dữ liệu.
2. Bấm New Territory.
   → Kỳ vọng: bị từ chối — không gửi request, hoặc 4xx kèm thông báo.
3. Đọc territory của partner (API).
   → Kỳ vọng: không có territory nào mang label đó.
**Kỳ vọng tổng:** không lưu được khoảng ngày ngược.
**Ghi chú:** FAILED 2026-11-04 (TC 12060525, **BUG-UI-050**, run_20261104_144743): lịch không khoá ngày nào trước Start, form POST `exclusivityStartDate` 2026-12-15 / `exclusivityEndDate` 2026-11-05 và BE trả 201 — bản API là PARTNER_API_TERRITORIES_017. Bản thân là TC negative; idempotency N/A.
#### PARTNER_UI_SA_PARTNER_MODULE_026
**Mô tả:** Quốc gia mà partner A đang giữ EXCLUSIVE không gán Exclusive cho partner B được trên trang Territory: hiện lỗi conflict, hộp thoại vẫn mở, không lưu gì (PRD §5.4 "Exclusive").
**Setup (điều kiện):** 2 partner Active tạm; A giữ Exclusive một quốc gia trong nhóm hiếm dùng (San Marino / Andorra / Monaco …, lấy quốc gia đầu tiên chưa ai giữ Exclusive) qua API.
**Các bước:**
1. New Territory → partner B, label riêng, cùng quốc gia, Exclusive → New Territory.
   → Kỳ vọng: `POST /v1/sa/territories` 400.
2. Đọc màn hình.
   → Kỳ vọng: toast báo conflict exclusive territory; hộp thoại Assign Territory vẫn mở.
3. Đọc territory của partner B (API).
   → Kỳ vọng: không có.
**Kỳ vọng tổng:** UI từ chối trùng Exclusive và nói rõ lý do.
**Ghi chú:** PASSED 2026-11-04 (TC 12060526, run_20261104_144743): toast "Failed to assign territory" + "Request failed — Exclusive territory conflict: countries already exclusively assigned to another partner". Bản API: PARTNER_API_TERRITORIES_012.
#### PARTNER_UI_SA_PARTNER_MODULE_027
**Mô tả:** Các filter Partner / Country / Exclusivity của trang Territory chỉ để lại dòng khớp và gửi đúng tham số.
**Setup (điều kiện):** 2 partner Active tạm: A giữ quốc gia X dạng Exclusive, B giữ quốc gia Y dạng Preferred (API, label khác nhau).
**Các bước:**
1. Mở trang mới → Exclusivity = Exclusive.
   → Kỳ vọng: request có `exclusivityType=exclusive`; mọi dòng là Exclusive; có label của A, không có label của B.
2. Mở trang mới → Partner = A.
   → Kỳ vọng: `partnerId=<A>`; cột PARTNER của mọi dòng là A; có label của A, không có của B.
3. Mở trang mới → Country = Y.
   → Kỳ vọng: `country=<Y>`; cột COUNTRIES của mọi dòng có Y; có label của B, không có của A.
**Kỳ vọng tổng:** mỗi filter chỉ trả territory khớp.
**Ghi chú:** PASSED 2026-11-04 (TC 12060527). Mỗi filter là popover gồm các dòng `[role=option]`; filter không lưu trên URL nên mỗi bước tải lại trang. Danh sách chỉ đọc: negative / idempotency N/A.
#### PARTNER_UI_SA_PARTNER_MODULE_028
**Mô tả:** Gán và xoá territory hiện trong SA Audit Log (category Partner), có tên territory và tên SA thực hiện (PRD §12 "Territory assignment changes").
**Setup (điều kiện):** Một partner Active tạm; user SA của UI gán rồi xoá một territory qua API.
**Các bước:**
1. Audit Log → category Partner; poll (≤ 2 phút — log ghi bất đồng bộ).
   → Kỳ vọng: ≥ 1 dòng có label của territory.
2. Đọc các dòng.
   → Kỳ vọng: có dòng `partner.territory.assigned` và dòng `partner.territory.removed`.
3. Đọc actor của từng dòng.
   → Kỳ vọng: tên của SA — không phải "Unknown user".
**Kỳ vọng tổng:** thay đổi territory truy được ai đã làm.
**Ghi chú:** FAILED 26/11/2026 (run_20261126_173837) ngay ở bước 1 — sau 140 giây không có dòng audit nào nhắc territory mới, cùng lỗi mất sự kiện Partner của **BUG-UI-031** (ghi ở đó dạng ALSO FAILS); chưa kiểm lại được BUG-UI-051 (bước 3) cho tới khi lỗi này được sửa. Trước đó: FAILED 2026-11-04 (TC 12060528, **BUG-UI-051**): có đủ 2 dòng, nhưng actor ghi **"Unknown user 6aa3…5283"** (dòng partner-account cùng phút ghi "Trang Le"). Dòng audit qua API có actor (`actor.userId`) — PARTNER_API_TERRITORIES_010 pass. Sự kiện Partner đã lên lại Audit Log (lần chạy này không gặp triệu chứng BUG-UI-031).

#### PARTNER_UI_SA_PARTNER_MODULE_029
**Mô tả test:** Trên ledger commission phía SA, SA approve 1 commission ACCRUED trong drawer, rồi mark paid kèm mã thanh toán → Paid; ledger và drawer hiện đúng số tiền và tên người duyệt.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal`: 1 deal Referral đã Won CÓ SẴN của partner Referral cố định (cùng điều kiện với API _025; không có → BLOCKED). Commission được tạo riêng cho lần chạy này qua API (1 lần giả lập thanh toán 1,200 USD trên deal đó; rate 12 % → net $144); approval chain được ghim là SA user của UI test (`sa_user_id`) — commission không có người tạo nên không phải tự duyệt. SA đăng nhập stgsa. Ledger (`/partners/commissions`) xếp commission mới nhất lên đầu và không có cột mã commission, nên setup kiểm qua API rằng commission mới nhất là của TC này, và mọi kết quả đều đọc lại theo id.
**Các bước:**
1. Dòng đầu ledger là commission đó: Accrued, đúng số tiền.
   → Expected: STATUS Accrued; GROSS và NET PAYOUT = số tiền commission theo đơn vị nguyên ($144).
2. Drawer chỉ có Reject và Approve Commission.
   → Expected: Status trong drawer là Accrued; actions = Reject, Approve Commission.
3. Approve Commission → Approved, hiện tên người duyệt.
   → Expected: drawer Status Approved; API `status=approved`; "Approved By" là tên người duyệt, không phải user id thô.
4. Mark as Paid kèm mã thanh toán → Paid.
   → Expected: drawer Status Paid; API `status=paid`, `paymentRef` = mã đã nhập; Payment Ref trong drawer hiện mã đó.
5. Commission đã paid chỉ còn Clawback.
   → Expected: actions = Clawback.
**Teardown:** không — commission PAID ở lại trên deal dùng chung.
**Expected (tổng):** SA approve và trả commission được ngay trong drawer; ledger hiện đúng số tiền và người duyệt.
**Ghi chú:** 26/11/2026 (run_20261126_173837): bước 1 PASS — BUG-UI-054 CLOSE 27/11/2026; vẫn FAIL ở bước 3 (BUG-UI-055). Trước đó: FAILED 2026-11-06 (TC 12060529, run_20261106_150409), chỉ ở bước 1 và 3 (cả hai soft-collect — luồng vẫn chạy đúng): GROSS / NET PAYOUT hiện **$1.44** cho commission $144 (ledger chia số tiền đơn vị nguyên cho 100 — **BUG-UI-054**), và "Approved By" hiện user id thô `6aa38ceace02b83220d35283` (**BUG-UI-055**). Portal partner hiện đúng cùng commission đó ($144 USD, có tên người duyệt).

#### PARTNER_UI_SA_PARTNER_MODULE_030
**Mô tả test:** SA clawback 1 commission PAID trong drawer (Clawback → Initiate Clawback: bắt buộc lý do, để trống số tiền = toàn bộ net) → Clawback; không còn thao tác nào.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal`: 1 deal Referral đã Won CÓ SẴN của partner Referral cố định (cùng điều kiện với API _025; không có → BLOCKED). Commission được tạo riêng cho lần chạy này qua API (1 lần giả lập thanh toán 1,200 USD trên deal đó; rate 12 % → net $144), rồi approve (QA approver) và mark paid qua API. SA đăng nhập stgsa. Ledger (`/partners/commissions`) xếp commission mới nhất lên đầu và không có cột mã commission, nên setup kiểm qua API rằng commission mới nhất là của TC này, và mọi kết quả đều đọc lại theo id.
**Các bước:**
1. Dòng đầu là commission đó, Paid, có Clawback.
   → Expected: STATUS Paid; actions trong drawer = Clawback.
2. Clawback mở 'Initiate Clawback', bị khoá khi chưa có lý do.
   → Expected: hộp thoại mở; Initiate Clawback bị khoá khi lý do trống.
3. Nhập lý do, để trống số tiền → clawback toàn bộ số tiền net.
   → Expected: drawer Status Clawback; API `status=clawback`, `clawbackAmountCents` = số tiền net (đơn vị nguyên), `clawbackReason` = lý do.
4. Commission đã clawback không còn thao tác nào.
   → Expected: không có nút thao tác.
**Teardown:** không — commission CLAWBACK ở lại trên deal dùng chung.
**Expected (tổng):** SA clawback được commission đã trả ngay trên UI, có lý do.
**Ghi chú:** PASSED 2026-11-06 (TC 12060530, run_20261106_150409). Hộp Initiate Clawback / Reject được tìm bằng CSS: khi mở chồng lên drawer, chúng bị ẩn khỏi cây accessibility nên tìm theo role không thấy gì. Chưa test ô số tiền một phần ("Clawback amount in $").

#### PARTNER_UI_SA_PARTNER_MODULE_031
**Mô tả test:** SA reject 1 commission ACCRUED trong drawer (Reject → Reject Commission: bắt buộc lý do) → Disputed (BE không có status "rejected"); không còn thao tác nào.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal`: 1 deal Referral đã Won CÓ SẴN của partner Referral cố định (cùng điều kiện với API _025; không có → BLOCKED). Commission được tạo riêng cho lần chạy này qua API (1 lần giả lập thanh toán 1,200 USD trên deal đó; rate 12 % → net $144); approval chain được ghim là SA user của UI test (`sa_user_id`). SA đăng nhập stgsa. Ledger (`/partners/commissions`) xếp commission mới nhất lên đầu và không có cột mã commission, nên setup kiểm qua API rằng commission mới nhất là của TC này, và mọi kết quả đều đọc lại theo id.
**Các bước:**
1. Dòng đầu là commission đó, Accrued, có Reject.
   → Expected: STATUS Accrued; actions trong drawer có Reject.
2. Reject mở 'Reject Commission', bị khoá khi chưa có lý do.
   → Expected: hộp thoại mở; Reject Commission bị khoá khi lý do trống.
3. Nhập lý do rồi Reject Commission → Disputed.
   → Expected: drawer Status Disputed; API `status=disputed`, `disputeReason` = lý do; Dispute Reason trong drawer hiện lý do đó.
4. Commission đã disputed không còn thao tác nào.
   → Expected: không có nút thao tác.
**Teardown:** không — commission DISPUTED ở lại trên deal dùng chung.
**Expected (tổng):** SA reject được commission trên UI, có lý do, và commission chuyển Disputed.
**Ghi chú:** PASSED 2026-11-06 (TC 12060531, run_20261106_150409). UI phía SA không có thao tác "Dispute" (chỉ có Reject trên dòng Accrued), dù API cho SA dispute commission Approved (API _026).

#### PARTNER_UI_SA_PARTNER_MODULE_032
**Mô tả test:** Menu ⋮ của dòng → Extend protection: hộp thoại bị khoá cho tới khi nhập số ngày + lý do, từ chối quá 180 ngày, và gia hạn hợp lệ đẩy ngày hết hạn protection ra đúng số ngày đã thêm.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa (`/partners/deals`). Deal được dựng trên partner tạm (xoá ở teardown) và do QA APPROVER (ADMIN2) đăng ký qua API, nên SA user của UI không bao giờ là người đăng ký — luật BE (probe 2026-11-06): người đăng ký không được approve, không được làm và không được gán mark-won approver. 1 deal APPROVED (chain = SA user của UI, chính user đó approve qua API) nên protection đang chạy; ghi lại `protectionExpiresAt`.
**Các bước:**
1. ⋮ Extend protection mở hộp thoại, bị khoá khi còn trống.
   → Expected: menu ⋮ có Extend protection; hộp thoại "Extend Protection" mở; nút Extend Protection bị khoá.
2. Quá 180 ngày bị từ chối; không có gì thay đổi.
   → Expected: 181 ngày + lý do → nút vẫn khoá (nếu mở và bấm được thì BE phải từ chối); `protectionExpiresAt` không đổi.
3. 30 ngày kèm lý do → ngày hết hạn lùi ra 30 ngày.
   → Expected: hộp thoại đóng; `protectionExpiresAt` = trước đó + 30 ngày.
**Teardown:** xoá partner tạm.
**Expected (tổng):** SA gia hạn protection của deal được trong khoảng 1–180 ngày, có lý do.
**Ghi chú:** PASSED 2026-11-06 (TC 12060532, run_20261106_172959). Bước 2 soft-collect. Hộp thoại chồng lên trang, tìm bằng CSS + câu chữ của nó ("Add days to this deal…"), không theo ARIA role.

#### PARTNER_UI_SA_PARTNER_MODULE_033
**Mô tả test:** Deal đã approve nhưng chưa có ai được mark won/lost: SA mở Assign approver, danh sách chọn không có người đăng ký deal, SA tự gán mình → Mark as Lost / Mark as Won mở khoá.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa (`/partners/deals`). Deal được dựng trên partner tạm (xoá ở teardown) và do QA APPROVER (ADMIN2) đăng ký qua API, nên SA user của UI không bao giờ là người đăng ký — luật BE (probe 2026-11-06): người đăng ký không được approve, không được làm và không được gán mark-won approver. 1 deal APPROVED chưa có `markWonApproverId`.
**Các bước:**
1. Cần mark-won approver: Mark as Lost / Won bị khoá.
   → Expected: drawer ghi "Needs mark-won approver"; Mark as Lost và Mark as Won bị khoá.
2. Assign approver: danh sách chọn không có người đăng ký deal.
   → Expected: hộp thoại "Assign mark-won approver" ("The person who registered the deal cannot be picked") → các lựa chọn của ô 1 không có email của ADMIN2.
3. Chọn SA user của UI, Assign → user đó là mark-won approver.
   → Expected: hộp thoại đóng; API `markWonApproverId` = SA user của UI.
4. Mark as Lost / Mark as Won mở khoá.
   → Expected: cả hai bật.
**Teardown:** xoá partner tạm.
**Expected (tổng):** mỗi deal có đúng 1 mark-won approver, không phải người đăng ký, và chỉ người đó đóng được deal.
**Ghi chú:** PASSED 2026-11-06 (TC 12060533, run_20261106_172959). Bước 2 soft-collect.

#### PARTNER_UI_SA_PARTNER_MODULE_034
**Mô tả test:** Mark-won approver được gán bấm Mark as Lost trong drawer của deal đã approve → LOST; deal đã lost không còn Mark as Won / Mark as Lost.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa (`/partners/deals`). Deal được dựng trên partner tạm (xoá ở teardown) và do QA APPROVER (ADMIN2) đăng ký qua API, nên SA user của UI không bao giờ là người đăng ký — luật BE (probe 2026-11-06): người đăng ký không được approve, không được làm và không được gán mark-won approver. 1 deal APPROVED; mark-won approver = SA user của UI (API).
**Các bước:**
1. Drawer có Mark as Lost, đang bật.
   → Expected: Mark as Lost bật.
2. Mark as Lost → deal LOST.
   → Expected: dòng hiện LOST; API `status=lost`.
3. Deal đã lost không còn Mark as Won / Mark as Lost.
   → Expected: drawer không có 2 nút này.
**Teardown:** xoá partner tạm.
**Expected (tổng):** mark-won approver đóng được deal là lost, 1 lần.
**Ghi chú:** PASSED 2026-11-06 (TC 12060534, run_20261106_172959). Mark as Lost thực hiện ngay — không xác nhận, không hỏi lý do (probe 2026-11-06); TC không assert điểm này.

#### PARTNER_UI_SA_PARTNER_MODULE_035
**Mô tả test:** Approver được gán reject deal đang registered kèm review note → REJECTED; SA user không nằm trong chain của deal không có Reject / Approve Deal.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa (`/partners/deals`). Deal được dựng trên partner tạm (xoá ở teardown) và do QA APPROVER (ADMIN2) đăng ký qua API, nên SA user của UI không bao giờ là người đăng ký — luật BE (probe 2026-11-06): người đăng ký không được approve, không được làm và không được gán mark-won approver. 2 deal REGISTERED: chain = SA user của UI / chain = SA user khác (ADMIN3, `second_approver_user_id`; không có → BLOCKED).
**Các bước:**
1. Ngoài chain: không có Reject, không có Approve Deal.
   → Expected: drawer deal của SA kia không có 2 nút này.
2. Approver nhập review note rồi reject → REJECTED.
   → Expected: dòng hiện REJECTED; API `status=rejected`; note được lưu.
3. Deal đã rejected không còn Reject / Approve Deal.
   → Expected: drawer không có 2 nút này.
**Teardown:** deal còn registered được ADMIN2 reject; xoá partner tạm.
**Expected (tổng):** chỉ approver trong chain mới reject được deal, và reject là trạng thái cuối.
**Ghi chú:** PASSED 2026-11-06 (TC 12060535, run_20261106_172959). Reject thực hiện ngay (không xác nhận).

#### PARTNER_UI_SA_PARTNER_MODULE_036
**Mô tả test:** Approval Settings (`/partners/approval-settings`) hiện đúng cấu hình approval chain mặc định của API; đổi default approver của Commission payouts thì Discard / Save bật; Discard trả về như cũ, Save lưu lại; số approver bắt buộc lớn hơn số người đã chọn thì không lưu được.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa. Cấu hình là GLOBAL: chụp snapshot qua `GET /v1/sa/approval-settings` trước. Chỉ đụng rule Commission payouts; không bao giờ đặt số bắt buộc = 0. Approver mới là QA approver (ADMIN2), hoặc SA user của UI nếu ADMIN2 đang giữ slot đó.
**Các bước:**
1. Mở trang.
   → Expected: "required approvers" của từng mục bằng API; Commission payouts có số slot approver bằng count; Save và Discard tắt.
2. Đổi approver #1 của Commission payouts, rồi Discard.
   → Expected: đổi xong thì Save / Discard bật; sau Discard các slot như cũ và rule trên API không đổi.
3. Đổi lại lần nữa rồi Save.
   → Expected: API `commission.defaultApprovers` = [approver mới]; rule partner không đổi; Save tắt lại.
4. Đặt required approvers = 2 khi chỉ chọn 1 approver.
   → Expected: Save vẫn tắt (nếu form vẫn cho lưu thì rule trên API vẫn phải không đổi).
**Teardown:** PUT lại snapshot (finally).
**Expected (tổng):** trang phản ánh rule đã lưu, sửa chưa lưu thì Discard được, Save thì lưu thật, chain thiếu người thì không lưu được.
**Ghi chú:** PASSED 2026-11-06 (TC 12060536, run_20261106_203604).

#### PARTNER_UI_SA_PARTNER_MODULE_037
**Mô tả test:** SA Deals (`/partners/deals`): 4 thẻ tổng và 8 tab trạng thái bằng `GET /v1/sa/deals/stats`.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa. Chỉ đọc. Đọc trang trước, rồi mới gọi API.
**Các bước:**
1. Đọc 4 thẻ tổng.
   → Expected: Total Estimated ACV (Won) = `wonEstimatedAcvCents` (đơn vị nguyên, trong sai số làm tròn K/M của thẻ); Pending approval = `byStatus.registered`; Won = `wonCount`; Conflict detected = `conflictedCount`.
2. Đọc 8 tab trạng thái.
   → Expected: All = `total`; Pending / Approved / In Progress / Won / Expired / Lost / Rejected = `byStatus` registered / approved / in_progress / won / expired / lost / rejected.
**Teardown:** không có — chỉ đọc.
**Expected (tổng):** mọi con số trên trang Deals bằng API stats.
**Ghi chú:** PASSED 2026-11-06 (TC 12060537, run_20261106_221900).

#### PARTNER_UI_SA_PARTNER_MODULE_038
**Mô tả test:** SA Directory (`/partners`): Total Partners / Active / Pending Approval / Premier Tier bằng số partner của toàn platform (`GET /v1/sa/partner-analytics` → `partners`).
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa. Chỉ đọc. Directory mở mặc định lọc Active và phân trang 20 — thẻ tổng không được phụ thuộc vào 2 thứ này.
**Các bước:**
1. Đọc 4 thẻ tổng.
   → Expected: Total Partners = `partners.total`; Active = `byStatus.active`; Pending Approval = `byStatus.pending`; Premier Tier = `byTier.premier`.
**Teardown:** không có — chỉ đọc.
**Expected (tổng):** thẻ tổng đếm toàn platform, không đếm theo trang/filter hiện tại.
**Ghi chú:** FAILED 2026-11-06 (TC 12060538, run_20261106_221900): Total Partners 87 vs 6460, Active 20 vs 87, Pending Approval 0 vs 83, Premier Tier 0 vs 12. Thẻ đang đếm dòng của list đang lọc (filter Active → 87 dòng; trang đầu → 20 Active) thay vì toàn platform. Đã log BUG-UI-057 (2026-11-06).

#### PARTNER_UI_SA_PARTNER_MODULE_039
**Mô tả test:** SA Analytics (`/partners/analytics`, năm hiện tại): mọi thẻ KPI, deal funnel và tier distribution bằng `GET /v1/sa/partner-analytics` cùng năm.
**Chuẩn bị (điều kiện tiên quyết):** SA user của UI đăng nhập stgsa. Chỉ đọc. Tiền tính bằng USD nguyên (ADR 029: field `…Cents` chứa đơn vị nguyên từ 2026-10-26).
**Các bước:**
1. Thẻ KPI.
   → Expected: Total Partners = `partners.total`; "N active" = `activeCount`; Total ARR (Programme) = `tierArr.totalCents`; Pending Payouts = `pendingCents` USD; Clawback Exposure = `clawbackExposureCents` USD; Win Rate = `funnel.winRate` × 100 %. Avg Deal Size chỉ ghi log, không assert (API trả 1 giá trị trung bình cho mỗi currency; cách trang gộp chưa được định nghĩa).
2. Deal funnel.
   → Expected: Registered / Approved / Closed / Won = `deals.funnel`.
3. Tier distribution.
   → Expected: Registered / Select / Advanced / Premier = `partners.byTier`.
**Teardown:** không có — chỉ đọc.
**Expected (tổng):** mọi con số trên Analytics bằng API.
**Ghi chú:** FAILED 2026-11-06 (TC 12060539, run_20261106_221900): bước 2–3 pass; bước 1 — Total ARR $20.52M vs 2.052.469.977, Pending Payouts $23.52 vs 2.352, Clawback Exposure $19.2 vs 1.920: 3 thẻ tiền bị chia 100 (vẫn xử lý kiểu cents trước ADR 029); Avg Deal Size lại không chia (không nhất quán). Đã log BUG-UI-058 (2026-11-06); cùng nguyên nhân với BUG-UI-054.

### UI · SECURITY_COMPLIANCE

TC bảo mật/tuân thủ cross-cutting — phần lớn SA-side / multi-partner / behavioral, nên chưa build trực tiếp được với setup partner-portal hiện tại.

#### PARTNER_UI_SECURITY_COMPLIANCE_001
**Mô tả:** Không xem được client của partner khác trên portal. Portal mở client theo URL (`/clients/<tenant id>`), nên đường tấn công cross-partner là một link đoán ra hoặc được chia sẻ: tenant của partner khác phải trả về y hệt một tenant không tồn tại — không có dữ liệu, và không có khác biệt "có nhưng không phải của bạn" để dò.
**Setup (điều kiện):** Partner dùng chung có ≥ 1 client (UI); 1 tenant gắn cho partner KHÁC, lấy từ ledger attribution phía SA (`GET /v1/sa/partner-attributions?status=active`, `clientTenantId` đầu tiên không có trong danh sách của partner).
**Các bước:**
1. Client của chính partner mở được (đối chứng).
   → Kỳ vọng: trang chi tiết client.
2. Mở client của partner khác bằng URL.
   → Kỳ vọng: "This client was not found."; không có ARR at signing / Client information / Commission terms trên trang.
3. Mở một id bịa (`999999`).
   → Kỳ vọng: trang giống hệt bước 2 (đã che id) — không lộ việc tồn tại.
**Kỳ vọng tổng:** partner không xem được, và cũng không xác nhận được sự tồn tại của, client của partner khác.
**Ghi chú:** PASSED 2026-11-04 (TC 12060901): tenant id của chính partner giờ lấy từ request danh sách — cột CLIENT hiện tên công ty từ 2026-11-03, và dùng tên đó trong /clients/<id> thì trả "This client was not found." PASSED 2026-10-23 (TC 12060901, tenant ngoài `000197`). Chỉ đọc. Bản chất là negative. API tương ứng cho phần chống dò: PARTNER_API_CLIENT_HEALTH_MSP_017.


#### PARTNER_UI_SECURITY_COMPLIANCE_002
**Mô tả:** Thao tác SA đã hoàn tất trên partner hiện trong SA Audit Log (stgsa `/audit-log`) kèm action và actor. File: `tests/blazeup/ui/partner_sa/test_sa_audit_log.py`.
**Setup (điều kiện):** 1 partner tạm do user SA của UI tạo và QA approver duyệt (qua API — thứ cần kiểm là log, không phải thao tác); xoá ở teardown.
**Các bước:**
1. Audit Log → category "Partner" có sự kiện của partner.
   → Kỳ vọng: ≥ 1 dòng nhắc tên partner (poll ≤ 2 phút — log ghi bất đồng bộ).
2. Dòng log có action và actor.
   → Kỳ vọng: có dòng `partner.account.approved` với actor "QA Automation".
**Kỳ vọng tổng:** thao tác SA trên partner truy vết được trong audit log.
**Ghi chú:** FAILED lại 27/11/2026 (run_20261127_101659) ở bước 1 — **BUG-UI-031 mở lại**: sự kiện 'Partner' mới nhất là 05:55 PM ngày 23/11; PASSED 03/11/2026. Trước đó: FAILED 2026-10-23 (TC 12060902) ở bước 1: sau 2 phút không có dòng nào của partner — sự kiện "Partner" mới nhất trên trang là lúc 08:18 PM ngày 22/10 (~21 giờ trước), tức sự kiện partner không còn vào SA Audit Log từ đó — **BUG-UI-031**. Bản thân trang vẫn chạy (sự kiện đăng nhập cùng phút vẫn hiện). Sự kiện category Partner có dạng `partner.account.approved` · actor · tên record (thấy ngày 22/10). Audit log riêng của sa-partners-api do PARTNER_API_AUDIT_LOG_* kiểm.


#### PARTNER_UI_SECURITY_COMPLIANCE_003
**Mô tả:** Wizard đăng ký chỉ BẮT BUỘC dữ liệu prospect đã thống nhất. PRD risk R7 (PDPA/PDPL — partner ở Việt Nam/UAE) giới hạn dữ liệu prospect lúc đăng ký ở "domain + name + email"; phạm vi đã chốt (QA, 2026-10-27): Country cũng bắt buộc, mọi field prospect khác phải là optional. Chỉ đọc — không submit.
**Setup (điều kiện):** Partner dùng chung; mở wizard ở bước 1 (form prospect).
**Các bước:**
1. Company name, domain, country, tên contact và email được hỏi dạng bắt buộc.
   → Kỳ vọng: Company name, Domain, Country, Full name, Email đều có dấu bắt buộc (`*` ở label).
2. Mọi field prospect khác là optional.
   → Kỳ vọng: Headcount, Logo URL, Phone, Title không có dấu bắt buộc.
**Kỳ vọng tổng:** form prospect không bắt buộc nhiều dữ liệu hơn phạm vi đã thống nhất.
**Ghi chú:** PASS 2026-11-03 (TC 12060903, theo phạm vi đã re-scope). Đổi phạm vi 2026-10-27: BUG-UI-032 (wizard hỏi quá R7) được QA close vì không phải bug — Country cần để tính giá plan theo nước (base price + giảm giá), kiểm conflict và chọn region tenant; Headcount / Logo URL / Phone / Title là optional. Trước đó FAILED 2026-10-23 theo cách hiểu R7 chặt (không field nào ngoài domain + name + email).

- PARTNER_UI_SECURITY_COMPLIANCE_004 — BLOCKED (Compliance: SA impersonation → placeholder "pending legal decision"; feature impersonation/legal-placeholder chưa implement trên build)

#### PARTNER_UI_SECURITY_COMPLIANCE_005
**Mô tả:** Đăng nhập bị từ chối trên form login của partner portal phải nói rõ lý do, và đăng nhập đúng vẫn vào được. Sai mật khẩu và email không tồn tại hiện cùng một thông báo về thông tin đăng nhập (không lộ email nào có tài khoản), vẫn ở `/login`, không reload, giữ email đã nhập; để trống thì trình duyệt chặn. Bản UI của BUG-API-045 (2061009 / 2061405 kiểm mã HTTP): BE đang đổi login bị từ chối từ 400 về lại 401 (dev, 2026-10-29), và FE nào coi mọi 401 là "hết phiên" sẽ hiện sai màn hình — nên mã HTTP của login chỉ được GHI LOG ở đây, không assert.
**Setup (điều kiện):** Một trình duyệt portal chưa đăng nhập ở `/login`; tài khoản channel partner (`PARTNER_CHANNEL_*`). An toàn lockout: tài khoản bị khoá sau 4 lần sai liên tiếp (PARTNER_API_PARTNER_USERS_015) — TC chỉ nhập sai MỘT lần trên tài khoản này rồi đăng nhập đúng ngay sau đó.
**Các bước:**
1. Email đúng + mật khẩu sai → Login.
   → Kỳ vọng: hộp lỗi hiện thông báo về thông tin đăng nhập ("Invalid credentials"); vẫn ở `/login`; trang không reload; email được giữ; không có chữ "session expired".
2. Email không tồn tại + mật khẩu bất kỳ → Login.
   → Kỳ vọng: đúng y thông báo của bước 1; vẫn ở `/login`.
3. Để trống email + mật khẩu → Login.
   → Kỳ vọng: không gửi request login; trình duyệt báo ô Email bắt buộc.
4. Email + mật khẩu đúng + mã 2FA.
   → Kỳ vọng: portal rời `/login` và Dashboard hiện ra.
**Kỳ vọng tổng:** đăng nhập bị từ chối được giải thích ngay trên form, không bị hiểu thành hết phiên, và không cản đăng nhập đúng.
**Ghi chú:** PASSED 2026-10-29 (TC 12060905). Cả 2 lần từ chối đều trả HTTP 400 "Invalid credentials" (BUG-API-045 vẫn còn trên staging) — chỉ ghi log, không assert, nên TC vẫn đúng khi bản fix 401 lên. Hộp lỗi là `role="alert"`; để trống thì trình duyệt chặn bằng `required` ("Please fill out this field.").
#### PARTNER_UI_SECURITY_COMPLIANCE_006
**Mô tả:** Người chưa đăng nhập mở bất kỳ trang portal nào bằng URL đều bị đưa về /login, và không có dữ liệu portal nào được trả về.
**Setup (điều kiện):** Trình duyệt portal chưa đăng nhập; ghi lại mọi response `…/partner/portal|directory/…`.
**Các bước:**
1. Mở từng trang portal bằng URL đều về /login.
   → Kỳ vọng: /dashboard, /deals, /commissions, /clients, /team, /resources, /profile và một trang chi tiết client (/clients/000417) đều kết thúc ở /login; form login hiện ra.
2. Không có dữ liệu portal nào được trả về khi chưa có phiên.
   → Kỳ vọng: không có response dữ liệu 2xx nào.
**Kỳ vọng tổng:** không truy cập được gì của portal nếu chưa đăng nhập.
**Ghi chú:** PASSED 2026-10-30 (TC 12060906).
#### PARTNER_UI_SECURITY_COMPLIANCE_007
**Mô tả:** "Forgot password?" kiểm tra email và trả lời mọi địa chỉ bằng cùng một câu trung lập, nên trang không cho biết ai có tài khoản. Chỉ gửi địa chỉ giả — gửi địa chỉ thật sẽ reset mật khẩu của tài khoản đó.
**Setup (điều kiện):** Trình duyệt portal chưa đăng nhập, ở /login.
**Các bước:**
1. 'Forgot password?' mở form reset.
   → Kỳ vọng: hiện "Reset your password"; nút Login biến mất.
2. Để trống email → nút Send bị khoá.
   → Kỳ vọng: "Send temporary password" bị disable.
3. Email sai định dạng → trình duyệt chặn.
   → Kỳ vọng: không gửi request reset; ô Email giải thích định dạng.
4. Email không tồn tại → 200 và câu trung lập (không lộ tài khoản).
   → Kỳ vọng: `POST …/partner/auth/forgot-password` 2xx; "If an account exists for that email, we've sent password-reset instructions."
5. 'Back to sign in' quay về form login.
   → Kỳ vọng: nút Login hiện ra.
**Kỳ vọng tổng:** form reset kiểm tra input và không bao giờ cho biết tài khoản có tồn tại hay không.
**Ghi chú:** PASSED 2026-10-30 (TC 12060907).
#### PARTNER_UI_SECURITY_COMPLIANCE_008
**Mô tả:** Form "Change Password" ở Profile từ chối form trống, mật khẩu xác nhận không khớp và mật khẩu hiện tại sai — mỗi trường hợp đều có thông báo — và một lần đổi bị từ chối (401) không làm đăng xuất user (FE không được hiểu 401 đó là hết phiên). Không bao giờ gửi một lần đổi có thể thành công: đây là tài khoản dùng chung.
**Setup (điều kiện):** Channel partner đã đăng nhập, ở /profile.
**Các bước:**
1. Form trống → không gửi gì, trình duyệt đánh dấu ô trống đầu tiên.
   → Kỳ vọng: không có request change-password; tooltip bắt buộc của chính trình duyệt ở ô Current Password ("Please fill out this field.").
2. Mới ≠ Xác nhận → 'New passwords do not match', không gửi gì.
   → Kỳ vọng: không có request; "New passwords do not match".
3. Mật khẩu hiện tại sai → bị từ chối có thông báo, vẫn đăng nhập.
   → Kỳ vọng: request bị từ chối (4xx); thông báo mật khẩu hiện tại sai; user vẫn đăng nhập.
**Kỳ vọng tổng:** mọi lần đổi bị từ chối đều nói lý do và giữ phiên.
**Ghi chú:** PASSED 2026-10-30 (TC 12060908). Bước 1: các ô có `required` nên TRÌNH DUYỆT tự hiện tooltip — không nằm trong DOM; TC đọc qua `validationMessage` của ô (bản đầu dò text trên trang, không thấy gì và báo nhầm "không có phản hồi"). Bước 2: "New passwords do not match". Bước 3: mật khẩu hiện tại sai → `POST …/change-password` 401 + "Current password is incorrect", vẫn đăng nhập. Bước 3 gửi MỘT mật khẩu hiện tại sai mỗi lần chạy trên tài khoản dùng chung.
#### PARTNER_UI_SECURITY_COMPLIANCE_009
**Mô tả:** User partner không phải admin tự bật và tắt xác thực 2 lớp (2FA) ở trang Profile, sau đó đăng nhập không bị hỏi mã. Chạy trên tài khoản Viewer cố định (`PARTNER_VIEWER_*`), không bao giờ trên admin dùng chung: admin không tắt được 2FA (PRD / dev, 2026-11-01 — "Disable" ở admin chỉ là cài lại). Tài khoản bắt đầu và KẾT THÚC với 2FA tắt; secret TC tạo ra bị bỏ đi.
**Setup (điều kiện):** Viewer đăng nhập (không bị hỏi mã); Profile hiện 2FA "Disabled" (không thì BLOCKED, hoặc khi chưa cấu hình `PARTNER_VIEWER_*`).
**Các bước:**
1. Bật 2FA (key + mã) → Enabled.
   → Kỳ vọng: "Set up" mở khung cài (QR + key nhập tay); mã sinh từ key đăng ký được (`POST …/mfa/totp/enroll` 2xx); badge là Enabled.
2. Tắt ngay → Disabled, và không còn gì mở.
   → Kỳ vọng: dialog chỉ hỏi mật khẩu hiện tại; `POST …/mfa/disable` 2xx; badge Disabled; khung cài KHÔNG tự mở lại và không có request `…/mfa/setup` mới.
3. Bật lại, rời trang, quay lại, Disable → sạch.
   → Kỳ vọng: vẫn Enabled sau khi qua Dashboard → Profile; Disable → Disabled; không có khung cài.
4. Đăng xuất rồi đăng nhập lại → không bị hỏi mã.
   → Kỳ vọng: Viewer vào được portal chỉ với email + mật khẩu.
**Kỳ vọng tổng:** user không phải admin tự quản 2FA của mình, và tắt 2FA để lại trạng thái sạch.
**Ghi chú:** FAILED 2026-11-02 (TC 12060909, **BUG-UI-045**), chỉ ở bước 2: vừa bật xong mà tắt ngay thì Disable trả 204 và badge là Disabled, nhưng trang gọi lại `…/mfa/setup` và tự mở lại khung cài với QR/key MỚI — người dùng phải bấm Cancel (QA phát hiện khi test tay trước). Bước 3–4 PASS. Mọi lần tải lại toàn trang đều chờ mạng yên: reload lúc request làm mới phiên (dùng một lần) đang chạy làm user bị đăng xuất (giống SHELL_004 / SHELL_007).
#### PARTNER_UI_SECURITY_COMPLIANCE_010
**Mô tả:** Nút Show / Hide password ở form đăng nhập hiện và che mật khẩu đã gõ mà không làm đổi giá trị. Không gửi gì.
**Setup (điều kiện):** Trình duyệt mới, chưa đăng nhập, ở /login.
**Các bước:**
1. Gõ một mật khẩu.
   → Kỳ vọng: ô nhập là `type=password` (bị che), giữ đúng giá trị đã gõ; có nút "Show password".
2. Bấm "Show password".
   → Kỳ vọng: `type=text` (đọc được), giá trị không đổi; nút đổi thành "Hide password".
3. Bấm "Hide password".
   → Kỳ vọng: lại `type=password`, giá trị không đổi; nút là "Show password".
**Kỳ vọng tổng:** user kiểm tra được mình đã gõ gì, và mặc định mật khẩu bị che.
**Ghi chú:** PASS 2026-11-02 (TC 12060910).
### UI · TRAINING

**Cả module BLOCKED — chưa deploy trên partner portal** (re-verify live 2026-07-30, probe kỹ: login sạch + wait đủ). Nav partner có 6 mục — Dashboard, Deals, Commissions, Directory, Resources, My Apps — **không có "Training"**; `/training`, `/certifications`, `/learning` **không render** `<main>`. Trải nghiệm training/certification mà các TC mô tả chưa build/expose (data certification có phía SA — tab Members của partner-detail SA có cột CERTIFICATE — nhưng không có trang Training phía partner). Unblock khi module Training deploy + có certification fixture.
- PARTNER_UI_TRAINING_001 — BLOCKED (xem trang Training: certifications + progress + modules locked/unlocked — module chưa deploy)
- PARTNER_UI_TRAINING_002 — BLOCKED (certification completed → status cập nhật: module chưa deploy)
- PARTNER_UI_TRAINING_003 — BLOCKED (continue learning path đang dở → module hiện tại mở: module chưa deploy)

### UI · E2E_REFERRAL

Các hành trình end-to-end của loại partner **Referral** qua cả 2 app, theo thứ tự hành trình: _001 tài khoản partner Referral được tạo ra như thế nào (mỗi run 1 partner throwaway, xoá khi xong); _002 1 deal trên tài khoản Referral cố định (`PARTNER_REFERRAL_*`) từ wizard portal tới commission đã trả (deal, tenant và commission giữ lại trên staging để soi). File: `tests/blazeup/e2e/partner/test_referral_ui.py`. Gắn marker `e2e`: chỉ chạy khi gọi riêng (`--execute <id>` / `--marker e2e`), không bao giờ chạy trong `--module partner`. Tách 2026-11-06 từ E2E_DEAL_LIFECYCLE + E2E_PARTNER_ONBOARDING (mỗi loại partner 1 feature, đánh số theo thứ tự hành trình).

#### PARTNER_UI_E2E_REFERRAL_001
**Mô tả:** Partner Referral từ lúc SA onboard tới lần đăng nhập portal đầu tiên có 2FA của admin: SA onboard trên Directory với Partner Type = Referral, partner được duyệt, SA mời portal user role Admin ở tab Members (Pending, link gửi qua mail), và lần đăng nhập portal đầu tiên của user đó bị đưa vào màn bắt buộc cài 2FA, enroll bằng key hiển thị, rồi đăng nhập lại bằng mật khẩu + mã.
**Setup (điều kiện):** 2 trình duyệt — SA dashboard (user SA của UI) và portal partner (bắt đầu ở trạng thái chưa đăng nhập: thông tin đăng nhập của user mới chỉ có giữa test). QA approver (ADMIN2) phải dùng được: admin tạo partner không bao giờ được tự duyệt, nên bước 2 đi qua QA approver bằng API.
**Các bước:**
1. SA mở Partners → Directory → **Onboard Partner**, điền Company Name + Business Email, chọn **Partner Type = Referral** và submit.
   → Kỳ vọng: partner tồn tại với `type` referral và `status` pending (API); trang detail hiện badge **Pending** và loại **Referral**.
2. QA approver duyệt partner (API).
   → Kỳ vọng: badge trạng thái trên detail là **Active**.
3. Ở tab **Members**, SA bấm **Add User**, điền First / Last Name, Email, chọn **Role = Admin** và bấm **Send Invitation** (không còn ô mật khẩu).
   → Kỳ vọng: toast "Invitation sent to …"; user mới hiện với role admin, trạng thái Pending.
4. User mới đăng nhập portal partner (email + mật khẩu).
   → Kỳ vọng: hiện màn bắt buộc **"Two-factor authentication required"**, có QR code và key nhập tay.
5. Âm rồi dương: user gõ mã sai (000000), rồi mã TOTP hiện tại tính từ key hiển thị.
   → Kỳ vọng: mã sai hiện **"Invalid TOTP code"** và màn hình vẫn ở đó; mã đúng đóng màn hình và dashboard load.
6. Ở một phiên trình duyệt mới, user đăng nhập bằng mật khẩu + mã TOTP hiện tại (ở cửa sổ 30 giây mới — mỗi mã chỉ được chấp nhận 1 lần).
   → Kỳ vọng: dashboard load; không còn màn cài 2FA.
7. Dashboard là của partner mới.
   → Kỳ vọng: panel Tier & Performance hiện **Registered**; **Active clients** = 0.
**Teardown:** xoá partner (soft delete, BUG-API-021).
**Kỳ vọng tổng:** SA onboard được partner Referral và cấp cho nó 1 admin có thể bảo vệ tài khoản bằng 2FA và đăng nhập.
**Ghi chú:** Từ 2026-11-02 (flow mời KYB/KYC, dev) bước 4–7 BLOCKED: user mới tự kích hoạt bằng link trong mail (token chỉ có trong hộp mail) — test tay; bước 1–3 vẫn chạy. Trước đây: PASS 2026-10-26 (lần chạy đầu). Probe cùng ngày: trên form Onboard và Add User, click chuột không mở combobox Partner Type / Role, bàn phím (focus + Enter) thì mở — page object chọn option theo cách đó; màn 2FA tự submit khi gõ đủ 6 số, và key được sinh lại mỗi lần load trang. Ai bắt buộc enroll 2FA (theo role hay theo tier) vẫn đang mở (PRD §9.1 vs architecture §14.8, OQ-14); TC này theo hành vi hiện tại của portal: **admin** bị bắt buộc cài. API tương ứng: PARTNER_API_E2E_REFERRAL_001. Đổi tên 2026-11-06 (tách E2E theo loại partner): trước là PARTNER_UI_E2E_PARTNER_ONBOARDING_003, TC 12060703 — nay là TC 12060701. Chạy 2026-11-07 (run_20261107_223628): bước 1–3 PASS, BLOCKED ở bước 4 đúng như dự kiến (kích hoạt qua mail).

#### PARTNER_UI_E2E_REFERRAL_002
**Mô tả:** Hành trình Referral qua cả 2 app trên partner Referral cố định (`PARTNER_REFERRAL_*` — wizard của partner này cố định deal type là Referral, billing direct, requirement 2.2): partner đăng ký deal trên wizard portal; SA duyệt và Mark as Won trong drawer Partners / Deals; test CHỜ provisioning chuyển `awaited` → `resolved`; portal thấy deal Won, tenant trong My Clients và client mới trên dashboard; 1 lần client thanh toán sinh ra commission mà portal hiện ACCRUED; SA duyệt và Mark as Paid trong drawer Partners / Commission; portal hiện PAID.
**Setup (điều kiện):** 2 trình duyệt — portal partner (tài khoản Referral + TOTP) và SA dashboard (user SA của UI). Có `SA_INTERNAL_API_KEY` (lần thanh toán đến từ công cụ test của BE, `POST /v1/sa/admin/test-payment-event`) và QA approver dùng được — thiếu thì BLOCKED. Data prospect lấy từ `config/blazeup/config.yaml` → `e2e.deal` (company / domain + token mỗi run, country Viet Nam, seat tối đa bằng tier cao nhất của plan được chọn, Actual ACV 1,200); tenant admin lấy từ `PROVISION_ADMIN_*` (.env), email plus-address theo run. Mốc ban đầu: thẻ "Active clients" trên dashboard portal. Sau bước 2, approval chain VÀ mark-won approver của deal được gán cho user SA của UI qua API; trước bước 10 gán luôn approval chain của commission (drawer SA chỉ hiện Approve / Mark as Won / Approve Commission cho người được gán; deal do partner tạo, commission do hệ thống tạo, nên user SA là approver hợp lệ).
**Các bước:**
1. Partner đăng ký deal trên wizard portal (company, domain, country, contact → plan đầu tiên, seat, ngày close → đọc currency ở Summary, xác nhận → Submit Deal).
   → Expected: register POST 200/201; có deal id; status `registered`.
2. Pipeline portal hiện deal ở Pending, gắn tag Referral.
   → Expected: trên Pipeline Snapshot của dashboard, card nằm ở cột PENDING với tag REFERRAL.
3. SA mở deal ở Partners / Deals, nhập review note, bấm **Approve Deal**.
   → Expected: dòng đọc REGISTERED trước và APPROVED sau.
4. Pipeline portal hiện deal Approved.
   → Expected: card nằm ở cột APPROVED.
5. SA mở lại deal, điền **WON DETAILS — TENANT ADMIN** (Actual ACV, Company Website, Industry, Admin First/Last Name, Admin Email, Admin Phone) rồi bấm **Mark as Won**.
   → Expected: request mark-won trả 2xx; dòng đọc WON.
6. Chờ provisioning chuyển `awaited` → `resolved` (SA API — không màn hình nào hiện trạng thái này; poll mỗi 30 giây, tối đa 100 phút).
   → Expected: ngay sau khi won `provisioningState` = `awaited`, sau đó `resolved`; có `wonTenantId` và `goLiveAt`. Log ghi từng lần đổi trạng thái và số phút đã chờ.
7. Pipeline portal hiện deal Won và tenant trong My Clients, kèm ARR at signing.
   → Expected: card ở cột WON; My Clients có tenant, STATUS ACTIVE; ARR AT SIGNING = Actual ACV nhập ở bước 5 (1,200.00), theo currency mà Summary hiện ở bước 1 — không quy đổi.
8. Dashboard đếm client mới.
   → Expected: "Active clients" = mốc ban đầu + 1.
9. 1 lần client thanh toán 1,200 USD trên tenant (công cụ test của BE, qua API); partner mở trang Commissions.
   → Expected: công cụ trả 200; có ĐÚNG 1 dòng commission cho invoice đó; sổ commission trên portal hiện nó (C#…) là **ACCRUED** kèm số tiền net (đơn vị nguyên).
10. SA mở Partners → Commission (dòng đầu là commission này), mở drawer và bấm **Approve Commission**.
   → Expected: dòng đọc Accrued; Status trong drawer chuyển **Approved**; API status `approved`.
11. SA bấm **Mark as Paid** kèm mã thanh toán; partner mở lại Commissions.
   → Expected: Status trong drawer **Paid**, Payment Ref = mã đã nhập; dòng trên sổ portal đọc **PAID**.
**Teardown:** thành công thì không xoá gì — deal, tenant và commission giữ lại trên staging (log có `KEPT on staging (referral): deal … → tenant …; commission …`). Run dừng trước Won thì reject (registered) hoặc mark lost (approved) deal.
**Expected (tổng):** deal của partner Referral đi từ wizard portal tới commission đã trả qua cả 2 app, và partner thấy được từng giai đoạn.
**Ghi chú:** Dựng lại 2026-11-06 (tách E2E theo loại partner; trước là PARTNER_UI_E2E_DEAL_LIFECYCLE_002, giữ TC id 12060702): bước 6 giờ CHỜ provisioning (win → resolved mất 19–72 phút trên staging, 2026-11-02..16 — bản thân độ trễ là BUG-API-060) thay vì fail sau 90 giây, và chạy luôn nhánh commission (bước 9–11) vì `SA_INTERNAL_API_KEY` đã mở được công cụ thanh toán. Số tiền trên trang SA Commission không assert ở đây (BUG-UI-054; SA_PARTNER_MODULE_029 đã kiểm). **Chưa chạy được.** 2026-11-16 (run_20261116_120934, run_20261116_121200): cả 2 lần BLOCKED trước bước 1 — `https://stgsa.blazeup.ai/login` giờ chuyển sang màn đăng nhập Google ("Sign in with Google — to continue to Blazeup-Staging") thay vì form email/mật khẩu của BlazeUp, nên không mở được phiên SA UI (đăng nhập SA qua API vẫn chạy; đăng nhập portal partner vẫn pass). Việc này chặn mọi TC UI phía SA, không riêng TC này; đang hỏi dev automation phải đăng nhập stgsa bằng cách nào. API tương ứng: PARTNER_API_E2E_REFERRAL_002.

### UI · E2E_RESELLER

Hành trình **Reseller** trên partner Channel cố định (`PARTNER_CHANNEL_*`, QA-AUTO Duncan PLC). Giữ nguyên như cũ — chỉ đổi tên ngày 2026-11-06: dev đang làm lại workflow Reseller (đăng ký deal reseller trả 403 `capability_required` từ ~2026-11-04), xong thì dựng lại hành trình. File: `tests/blazeup/e2e/partner/test_reseller_ui.py`. Gắn marker `e2e`. Chưa có MSP (requirement 2.2 chưa định nghĩa deal type cho MSP, và luồng MSP tự provision ở PRD §7.3 chưa có trên portal).

#### PARTNER_UI_E2E_RESELLER_001
**Mô tả:** Hành trình Reseller qua cả 2 app trên partner Channel cố định (`PARTNER_CHANNEL_EMAIL`, QA-AUTO Duncan PLC — partner Channel đăng ký deal Reseller): partner đăng ký deal trên wizard portal, SA duyệt và mark won trong drawer Partners / Deals, tenant được provision, và portal thấy deal đi qua pipeline, tenant trong My Clients và client mới trên dashboard.
**Setup (điều kiện):** 2 trình duyệt — portal partner (tài khoản + TOTP) và SA dashboard (user SA của UI). Data prospect lấy từ `config/blazeup/config.yaml` → `e2e.deal` (company / domain + token mỗi run, country Viet Nam, 10 seat — tối đa bằng tier seat cao nhất của plan được chọn (plan không cho overage sẽ từ chối khi Mark as Won), Actual ACV $1,200); tenant admin lấy từ `PROVISION_ADMIN_*` (.env), email plus-address theo run. Mốc ban đầu: thẻ "Active clients" trên dashboard portal. Sau bước 2, approval chain VÀ mark-won approver của deal được gán cho user SA của UI qua API (drawer SA chỉ hiện Approve / Mark as Won cho người được gán; deal do partner đăng ký nên user SA là approver hợp lệ).
**Các bước:**
1. Partner đăng ký deal trên wizard portal (company, domain, country, contact → plan đầu tiên, seat, ngày close → đọc currency ở bước Summary ("I confirm this deal is in <CURRENCY>"), xác nhận → Submit Deal).
   → Kỳ vọng: POST register 200/201; có deal id; status `registered`.
2. Pipeline của portal hiện deal ở Pending, kèm deal type.
   → Kỳ vọng: trên Pipeline Snapshot của dashboard, thẻ của deal nằm ở cột PENDING với tag do loại partner quyết định (RESELLER).
3. SA mở deal ở Partners / Deals (dòng → drawer), ghi review note, bấm **Approve Deal**.
   → Kỳ vọng: dòng là REGISTERED trước và APPROVED sau (drawer tự đóng sau thao tác).
4. Pipeline của portal hiện deal Approved.
   → Kỳ vọng: thẻ nằm ở cột APPROVED.
5. SA mở lại deal, điền **WON DETAILS — TENANT ADMIN** (Actual ACV ($), Company Website, Industry, Admin First/Last Name, Admin Email, Admin Phone) và bấm **Mark as Won**.
   → Kỳ vọng: dòng là WON.
6. Tenant được provision (API SA).
   → Kỳ vọng: status `won`; có `wonTenantId`; `provisioningState='resolved'`.
7. Pipeline của portal hiện deal Won và tenant trong My Clients, kèm ARR at signing.
   → Kỳ vọng: thẻ nằm ở cột WON; My Clients có dòng của tenant id, STATUS ACTIVE; ARR AT SIGNING = Actual ACV SA đã nhập ở bước 5 (1,200.00), theo currency mà Summary của wizard hiện ở bước 1 (mã ISO hoặc ký hiệu, vd ₹ cho INR) — không quy đổi.
8. Dashboard đếm thêm client mới.
   → Kỳ vọng: "Active clients" = mốc ban đầu + 1.
**Teardown:** không có khi pass — deal và tenant giữ lại trên staging (log in `KEPT on staging (Reseller): deal … → tenant …`). Run dừng trước Won thì deal bị reject (đang registered) hoặc mark lost (đang approved).
**Kỳ vọng tổng:** deal partner đăng ký được SA duyệt và mark won trên UI, provision ra tenant, và partner thấy deal qua pipeline, thấy client (với số tiền won theo currency của deal) và thấy trên dashboard.
**Ghi chú:** Chỉ đổi tên 2026-11-06 (tách E2E theo loại partner; trước là PARTNER_UI_E2E_DEAL_LIFECYCLE_001, TC 12060701 — nay là TC 12061101); giữ nguyên như cũ tới khi dev làm lại xong flow Reseller, chưa chạy lại. **Chạy 2026-11-04** (run_20261104_153318, sau khi sửa theo D2): FAILED, nhưng vì 2 nguyên nhân mới, trước các bước D2 — Channel (_001): đăng ký → 403 "The partner is not enabled to register reseller deals." (`capability_required`; capability reseller-qualification mới, chưa bật cho partner Channel dùng chung); Referral (_002): provisioning đứng ở `awaited` (> 5 phút, không có `provisioningError`), nên tenant không lên My Clients. Bước 4 của API _002 lưu `actualAcvCents` 1200 (đúng phần sửa D2). Sửa 2026-11-03: test UI chỉ kiểm giá trị trên UI — bước 6 không còn assert field BE `actualAcvCents`; bước 7 so ARR AT SIGNING trên My Clients với Actual ACV nhập lúc Mark as Won và currency hiện ở Summary của wizard. Số tiền là đơn vị nguyên theo currency của plan, không quy đổi (quyết định team, `PRD_CHANGES_vi.md` D2) — BUG-UI-030 không phải bug. Chưa chạy lại sau khi sửa. Lần chạy trước 2026-10-26 (deal `6adecc4545ad682428b6dc25` → tenant `000398`): mọi bước pass trừ bước 6 — **`actualAcvCents` = 1200 khi nhập Actual ACV ($) 1,200** (**BUG-UI-030**, câu hỏi đơn vị đang mở). Nhánh commission (payment → commission → paid) không phải là bước: automation không có cách kích payment (`POST /v1/sa/admin/test-payment-event` trả 403), nên TC kết thúc BLOCKED khi mọi bước đều pass. Thay đổi 2026-10-26: trạng thái phía portal đọc từ **Pipeline Snapshot** của dashboard (các deal hoạt động gần nhất của mỗi stage) — danh sách Deals không còn sắp theo mới nhất, nên deal vừa tạo không chắc nằm ở trang 1; thẻ KPI đổi nhãn thành **"Active clients"** (trước là "Active Tenants"); bước 2 kiểm thêm tag deal type. Lịch sử: chạy lần đầu 2026-10-23 (deal `6adaf79b9a4ed92d0cec2c2f` → tenant `000388`). Selector probe 2026-10-23: ô Admin Phone mặc định theo nước của PROSPECT (+84), nên số US bị chặn ở client và Mark as Won không gửi gì. API tương ứng: PARTNER_API_E2E_RESELLER_001.

## 2. API

### API · AUTH_ACCESS_CONTROL

> Auth flow partner. Session được mint self-contained từ phía SA
> (`utils.partner_portal`). Endpoint auth (`/partner/auth/*`) trả token + `/me`
> identity ở TOP LEVEL (không có wrapper `data`). Không phải resource-create → không
> idempotency duplicate-create; mỗi TC tự gồm negative riêng (rejection/invalidation).

#### PARTNER_API_AUTH_ACCESS_CONTROL_001
**Mô tả test:** Partner JWT hợp lệ authorize một request scope-partner.
**Chuẩn bị (điều kiện tiên quyết):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
1. SA tạo một partner.
2. SA duyệt partner (pending → active).
3. SA mời một partner user (trả về email + tempPassword).
4. Login bằng user đó → lấy partner JWT.
**Các bước:**
1. GET /partner/auth/me với partner JWT.
   → Expected: 200, trả về identity (userId + email).
**Expected (tổng):** Một partner JWT hợp lệ authorize các request scope-partner.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105323) trên member test cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED — verified 2026-06-25. Không phụ thuộc sa-plans.

#### PARTNER_API_AUTH_ACCESS_CONTROL_002
**Mô tả test:** Token non-partner / thiếu token trên partner API là unauthorized.
**Các bước:**
1. GET /partner/auth/me không có token → 401.
2. GET /partner/auth/me với một token non-partner (SA admin) → 401.
**Expected (tổng):** Token thiếu / non-partner bị từ chối (401).
**Ghi chú:** PASSED — verified 2026-06-25. (Dùng SA admin token để xấp xỉ "tenant JWT" — một token non-partner.) Không phụ thuộc sa-plans.

#### PARTNER_API_AUTH_ACCESS_CONTROL_003
**Mô tả test:** Cross-partner access — một partner JWT không đọc được deal của partner khác (tenant isolation).
**Chuẩn bị (điều kiện tiên quyết):**
1. Partner A = partner Referral cố định đăng ký một deal; lấy id.
2. Partner B = partner Channel cố định (`PARTNER_CHANNEL_*`), session riêng.
**Các bước:**
1. Partner B gọi GET /partner/portal/deals/{A_deal_id}.
   → Expected: bị từ chối với **404** (ưu tiên — giấu sự tồn tại) hoặc **403** — không bao giờ 400 — và deal của A KHÔNG có trong body.
**Expected (tổng):** Một partner không truy cập được deal của partner khác — bị từ chối, không lộ dữ liệu.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED — verified 2026-07-23. Case cross-entity của rule-5. BE giờ trả **404** cho cross-partner access (giấu sự tồn tại của resource); lỗ hổng cũ (gán nhầm 400) đã được fix. Tenant isolation vẫn đúng (không lộ dữ liệu). Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_AUTH_ACCESS_CONTROL_004
**Mô tả:** MFA của partner theo role: ADMIN không lấy được phiên chỉ bằng mật khẩu (login trả thử thách 2FA; thử thách không phải phiên; mã sai bị từ chối; mã đúng mới mở phiên), còn user không phải admin đã tắt 2FA thì nhận phiên ngay từ mật khẩu.
**Setup (điều kiện):** Admin Referral cố định (`PARTNER_REFERRAL_*`, đã enroll TOTP) và member test Viewer cố định của Referral (`test_members.referral`, 2FA tắt, SA reset). BLOCKED khi chưa cấu hình tài khoản Referral.
**Các bước:**
1. Admin đăng nhập đúng mật khẩu.
   → Kỳ vọng: 2xx với `mfaRequired` true, `method` totp, có `challengeToken`, KHÔNG có `accessToken`.
2. GET /auth/me bằng challenge token.
   → Kỳ vọng: 401 — thử thách không phải phiên.
3. POST /auth/mfa/verify với mã sai.
   → Kỳ vọng: 401, không có token.
4. POST /auth/mfa/verify với mã hiện tại (cửa sổ 30 giây mới).
   → Kỳ vọng: 2xx có `accessToken`; /auth/me → role admin, `mfaEnrolled` true.
5. Viewer đăng nhập bằng mật khẩu.
   → Kỳ vọng: có `accessToken` ngay, không có `mfaRequired`; /auth/me → role viewer, `mfaEnrolled` false.
**Teardown:** không có — không thay đổi gì (không bao giờ tắt 2FA của admin).
**Kỳ vọng tổng:** mọi phiên của admin đều phải qua lớp xác thực thứ hai; role khác tự chọn.
**Ghi chú:** PASS 2026-11-17 (TC 2061004). Mở được nhờ câu trả lời "theo role" cho OQ-14 (dev, 2026-11-01: admin bắt buộc 2FA, không tắt hẳn được — "Disable" là cài lại; role khác được tắt). Đăng nhập admin làm phiên khác của tài khoản Referral hết hạn — fixture `referral_portal` tự đăng nhập lại khi gặp 401.

#### PARTNER_API_AUTH_ACCESS_CONTROL_005
**Ghi chú (BLOCKED):** MSP scope guard (PRD §9.2): MSP partner truy cập payroll/salary/health data của tenant đang quản lý phải bị cấm (403). Không có API surface trong Partner Platform để chạm — payroll nằm ở service HR/tenant riêng (module Payroll của sản phẩm lõi), ngoài sa-partners-api/sa-auth-api/connectors-api (grep cả 3 spec live → 0 endpoint payroll/salary, re-verify 2026-07-22). Còn cần MSP partner + managed tenant, mà MSP tenant provisioning cũng đang blocked (CLIENT_HEALTH_MSP_006). Unblock khi có payroll surface + MSP scope reachable từ domain này.

#### PARTNER_API_AUTH_ACCESS_CONTROL_006
**Ghi chú (BLOCKED):** MSP scope guard (PRD §9.2: "Export data ❌"): MSP partner export hồ sơ nhân viên của tenant đang quản lý phải bị cấm. Không có API surface trong Partner Platform — không có endpoint export-employee ở đây (chỉ có `/v1/sa/audit-logs/export` = export audit log của SA, không liên quan); hồ sơ nhân viên nằm ở service HR/tenant riêng. Cùng phụ thuộc như _005 (cần MSP partner + managed tenant, cũng đang blocked). Unblock khi có surface export-employee + MSP scope reachable từ domain này.

#### PARTNER_API_AUTH_ACCESS_CONTROL_007
**Mô tả test:** Refresh token hợp lệ cấp một access token mới (không cần re-login).
**Chuẩn bị (điều kiện tiên quyết):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. POST /partner/auth/refresh với refresh token đã lấy.
   → Expected: 200, một accessToken mới (khác cái ban đầu).
2. Access token mới authorize GET /partner/auth/me.
   → Expected: 200.
3. POST /partner/auth/refresh với một refresh token không hợp lệ.
   → Expected: 401.
**Expected (tổng):** Refresh cấp một access token mới hoạt động; refresh không hợp lệ bị từ chối.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105323) trên member test cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED — verify lại 2026-10-14. Ngày 13–14/10 từng fail với "the refreshed access token must differ": lỗi canh thời gian của TEST, không phải defect. Access JWT chỉ có `iat` (tính theo giây), `exp`, `sid`, `type` — không có `jti` — nên token cấp lại trong cùng giây với lúc login giống hệt từng byte. Probe: cách nhau 1 giây thì token khác, và refresh token cũ bị từ chối (401), tức xoay vòng token hoạt động đúng. Test giờ chờ 1.1 giây trước khi refresh. Không phụ thuộc sa-plans.

#### PARTNER_API_AUTH_ACCESS_CONTROL_008
**Mô tả test:** Logout invalidate refresh token.
**Chuẩn bị (điều kiện tiên quyết):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. POST /partner/auth/logout với access token.
   → Expected: 200/204.
2. POST /partner/auth/refresh với refresh token (đã bị invalidate).
   → Expected: 401.
**Expected (tổng):** Sau logout refresh token không thể cấp một access token nữa.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105323) trên member test cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED — verified 2026-06-25. Không phụ thuộc sa-plans.

#### PARTNER_API_AUTH_ACCESS_CONTROL_009
**Mô tả test:** Change password cập nhật credential (mới hoạt động, cũ fail).
**Chuẩn bị (điều kiện tiên quyết):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. POST /partner/auth/change-password với một currentPassword SAI.
   → Expected: 401 ("Current password is incorrect").
2. POST /partner/auth/change-password với currentPassword đúng.
   → Expected: 200/204.
3. Login bằng password MỚI.
   → Expected: 200/201 + accessToken.
4. Login bằng password CŨ.
   → Expected: 401.
**Expected (tổng):** Đổi password từ chối một current sai; credential mới hoạt động, cũ bị từ chối.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105323) trên member test cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: FAILED by design (`be_gap`, loại khỏi merge gate; **BUG-API-045**) — verified 2026-10-14. Bước 1–3 pass. Bước 4: mật khẩu cũ ĐÃ bị từ chối, nhưng trả **400** "Invalid credentials" thay vì **401**. Đến 2026-10-09 vẫn là 401 (khi đó PASSED), và các phần khác của module auth partner vẫn trả 401 (sai mật khẩu hiện tại ở bước 1, refresh token sai, thiếu token). Cùng nguyên nhân làm fail PARTNER_API_PARTNER_TEAM_005. Không phụ thuộc sa-plans.
#### PARTNER_API_AUTH_ACCESS_CONTROL_010
**Mô tả:** Partner user tự yêu cầu reset mật khẩu (POST /sa-partners-api/v1/partner/auth/forgot-password). Chứng minh bằng hiệu ứng, không cần mailbox: mật khẩu vừa dùng được phải ngừng hoạt động.
**Setup (điều kiện):** Một member test cố định (member Sales của `test_members.run_on`, config/blazeup/config.yaml), SA reset (enable → unlock → mật khẩu tạm mới) rồi đăng nhập — test sau dùng nó sẽ reset lại, nên đổi mật khẩu ở đây không ảnh hưởng gì. Tốn MỘT lần gọi trong quota per-IP dùng chung.
**Các bước:**
1. Đăng nhập bằng mật khẩu SA vừa reset.
   → Mong đợi: HTTP 200 — nếu không thì hỏng fixture chứ không phải hỏng endpoint.
2. POST forgot-password cho email đó.
   → Mong đợi: đúng message cố định "If an account exists for that email, we've sent password-reset instructions."; body không chứa tempPassword/accessToken/refreshToken/newPassword.
3. Login lại bằng mật khẩu CŨ.
   → Mong đợi: bị từ chối — credential đã bị xoay trước khi mail được gửi.
**Teardown:** không có (member được reset bởi test dùng nó tiếp theo).
**Mong đợi (tổng thể):** reset thật sự xoay credential và không lộ gì.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASSED, mật khẩu cũ → 401. Endpoint này bị ghi "không build được — không đọc được inbox" hôm 2026-09-16; điều đó sai. `forgotPassword` xoay mật khẩu rồi MỚI gửi mail (`partner-auth.service.ts:798` → `generateTempPassword` → `updateUserPassword`), nên hiệu ứng quan sát được đúng như cách PARTNER_TEAM_005 chứng minh reset phía admin. Một endpoint reset mà trả ngược credential mới về còn tệ hơn là vô dụng, nên bước 2 kiểm cả body chứ không chỉ status.

#### PARTNER_API_AUTH_ACCESS_CONTROL_011
**Mô tả:** Cặp negative/security của _010: dò user, input sai định dạng, và rate limit.
**Setup (điều kiện):** Một địa chỉ đã đăng ký: member test Finance cố định của `test_members.run_on` (không phải member Sales mà _010 dùng — bước 4 cố ý tiêu hết quota reset theo email của địa chỉ này). Tốn tối đa 8 lần gọi trong quota per-IP.
**Các bước:**
1. POST forgot-password với email='not-an-email'.
   → Mong đợi: HTTP 400 từ DTO validation.
2. POST cho một email ĐÃ ĐĂNG KÝ, rồi một email lạ, và so sánh.
   → Mong đợi: cùng status code VÀ cùng body — bất kỳ khác biệt quan sát được nào cũng là một oracle để dò user. Service return sớm với user lạ ("silent no-op: no email, no write, no audit") và controller không bao giờ rẽ nhánh theo kết quả.
3. Lặp lại request cho một địa chỉ tới khi bị từ chối.
   → Mong đợi: HTTP 429 trong cửa sổ 5 lần/email đã đặc tả.
**Teardown:** không có.
**Mong đợi (tổng thể):** endpoint không tiết lộ tài khoản nào và không dùng để flood một địa chỉ được.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASSED — 429 sau 5 request; email đã đăng ký và email lạ không phân biệt được. CẢNH BÁO cho người chạy: quota CÒN tính theo IP (20 lần / 15 phút) và dùng chung cho mọi thứ sau địa chỉ đó. Module này tốn ~9 lần mỗi run, nên hai run liên tiếp thì vừa, run thứ ba trong cùng cửa sổ sẽ bắt đầu gặp 429. TC viết để coi 429 sớm là bằng chứng limit tồn tại chứ không phải fail, và báo UNPROVEN cho bước 2 nếu quota hết trước khi kịp so sánh.

> **Auth hardening v26 (thêm 2026-10-20, PR #146).** _012.._016 phủ các hành vi mà tài liệu BE §1.2–§1.4 đưa vào. **Mỗi TC tự dựng partner + user riêng**, vì chúng cố ý thu hồi session và suspend partner — dùng chung tài khoản với test khác là làm hỏng test đó. Đo 2026-10-20: refresh token dùng một lần; dùng lại token đã bị thay **trong 30 s** thì chỉ lần gọi đó hỏng (tình huống hai tab đua nhau), còn **sau 30 s** thì thu hồi cả session (nghi bị đánh cắp); suspend partner giết session của các user ngay ở request kế tiếp. Tất cả đúng y tài liệu — không phát hiện defect.

#### PARTNER_API_AUTH_ACCESS_CONTROL_012
**Mô tả:** Tình huống hai tab đua nhau. Tab A refresh; tab B một lát sau refresh bằng đúng token mà A vừa thay. Lần gọi thứ hai phải bị từ chối — refresh token chỉ dùng một lần — nhưng **không được** kéo cả session sập theo, vì user không làm gì sai: tab A đang giữ một cặp token mới hoàn toàn hợp lệ. Nếu chỗ này thu hồi cả session thì ai mở hai tab cũng bị đăng xuất ngẫu nhiên. TC còn chốt luật "đang bay": access token **cũ** vẫn dùng được tới khi hết hạn, nên các request đang trên đường khi refresh xảy ra không bị hỏng.
**Setup (tiền đề):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. Setup: một member test cố định, đã đăng nhập.
   → Kỳ vọng: login trả về cặp access + refresh token.
2. Refresh trả về cặp **mới** và loại bỏ refresh token cũ.
   → Kỳ vọng: HTTP 200 với đủ hai token, và refresh token mới khác token cũ (đã được xoay vòng). Chờ 1,1 s trước, vì JWT access chỉ mang `iat` tính theo giây.
3. Dùng lại token vừa bị thay ngay lập tức thì bị từ chối.
   → Kỳ vọng: 401 — refresh token chỉ dùng một lần.
4. Session **sống sót** sau lần dùng lại của tab thua.
   → Kỳ vọng: access token mới **và** access token cũ đang bay đều còn hợp lệ (`GET /auth/me` → 200).
5. Cặp token thắng vẫn refresh bình thường.
   → Kỳ vọng: refresh token mới refresh tiếp được với 200.
**Teardown:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Kỳ vọng tổng:** Dùng lại trong cửa sổ ân hạn 30 s thì chỉ riêng lần đó hỏng; session sống sót.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105323) trên member test cố định. Cố ý thu hồi phiên của member là an toàn: test kế tiếp sẽ reset lại. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-20).

#### PARTNER_API_AUTH_ACCESS_CONTROL_013
**Mô tả:** Ngoài cửa sổ ân hạn, một lần dùng lại không còn là chuyện hai tab đua nhau — client hợp lệ đã có thừa thời gian lưu cặp mới, nên **người khác** đang giữ token cũ. BE coi đó là bị đánh cắp và **thu hồi toàn bộ session**: mọi token sinh ra từ lần đăng nhập đó đều chết, kể cả cặp mới "tốt", và user phải đăng nhập lại. Đây là tính chất khiến một refresh token bị đánh cắp **bị phát hiện** thay vì âm thầm dùng được suốt bảy ngày. Cố ý chờ hơn 30 giây.
**Setup (tiền đề):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. Setup: một member test cố định, đã đăng nhập.
   → Kỳ vọng: login trả về cặp access + refresh token.
2. Refresh một lần, rồi chờ quá cửa sổ ân hạn.
   → Kỳ vọng: refresh trả cặp mới; sau đó test chờ 31 s.
3. Dùng lại token đã bị thay thì bị từ chối.
   → Kỳ vọng: 401.
4. …và **toàn bộ** session giờ đã bị thu hồi.
   → Kỳ vọng: access token mới, access token cũ và refresh token **mới** đều trả 401.
**Teardown:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Kỳ vọng tổng:** Dùng lại muộn một refresh token đã bị thay sẽ thu hồi mọi token của lần đăng nhập đó.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105323) trên member test cố định. Cố ý thu hồi phiên của member là an toàn: test kế tiếp sẽ reset lại. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-20). Đo được: sau lần dùng lại muộn, access token mới trả 401 "Partner session is no longer valid".

#### PARTNER_API_AUTH_ACCESS_CONTROL_014
**Mô tả:** Trước v26, suspend một partner **không hề đụng** tới các user của nó, nên họ vẫn có toàn quyền — kể cả commission và tài khoản ngân hàng — chừng nào token còn sống. Giờ **request kế tiếp** của các user đó phải hỏng, refresh token phải chết theo, và họ không được đăng nhập lại dễ dàng. Việc suspend lặp lại được tài liệu ghi là an toàn và cũng được phủ, vì "suspend lại lần nữa" chính là hướng dẫn FE đưa ra khi việc thu hồi chỉ thành công một phần.
**Setup (tiền đề):** Partner CỐ ĐỊNH chỉ dùng cho TC này — `test_members.suspend_target` (QA-AUTO Suspend Target, PAR-062205) — đang active (nếu lần chạy trước để lại suspended thì reactivate trước); member viewer `+qa-suspend-1` (kích hoạt tay một lần qua mail) được reset qua SA API rồi đăng nhập, session được xác nhận hoạt động.
**Các bước:**
1. Setup: member của partner suspend-target, đã đăng nhập.
   → Kỳ vọng: `GET /auth/me` trả 200 trước khi suspend.
2. SA suspend partner → 201, báo thu hồi sạch.
   → Kỳ vọng: `POST /v1/sa/partners/{id}/deactivate` trả 201, partner đọc ra `status: suspended`, và `sessionRevocationFailed` vắng mặt.
3. Session đang sống của user bị từ chối ngay ở **request kế tiếp**.
   → Kỳ vọng: access token đang sống trả 401 và refresh token trả 401.
4. User không thể đăng nhập lại dễ dàng.
   → Kỳ vọng: một lần login mới bị từ chối với 4xx. Chỉ assert mã trạng thái — câu thông báo đã được lên kế hoạch thay đổi (§5).
5. Suspend lại lần nữa là an toàn.
   → Kỳ vọng: gọi deactivate lần nữa trả 2xx.
**Teardown:** Reactivate partner (`POST /v1/sa/partners/{id}/reactivate`) — luôn chạy, kể cả khi một bước fail. Không bao giờ xoá partner này.
**Kỳ vọng tổng:** Suspend partner chấm dứt session của các user và chặn họ quay lại.
**Ghi chú:** PASSED 27/11/2026, 2 lần liên tiếp (lần 2 là run_20261127_194229): suspend → /me và refresh 401, đăng nhập lại 400, suspend lần nữa 201, teardown reactivate 201; lần chạy sau member vẫn đăng nhập lại được. Gỡ chặn 27/11/2026: SA reset mật khẩu từ chối user chưa kích hoạt (409 "This user has not activated their account yet"), nhưng partner bị suspend thì reactivate được (route lấy từ trace của SA_PARTNER_MODULE_016), nên một member kích hoạt tay trên partner riêng dùng được cho mọi lần chạy. Chừng nào member chưa kích hoạt thì TC báo BLOCKED ("was never activated"). Trước đó: BLOCKED (manual) từ 2026-11-03: suspend cần một partner dùng-một-lần có user đăng nhập được, user mới chỉ đăng nhập được sau khi kích hoạt qua mail, và không partner cố định nào được suspend (không có đường quay lại). TC skip trước khi tạo bất cứ thứ gì nên không tốn lời mời. Trước đó: PASSED (2026-10-20). Quan sát được nhưng **cố ý không assert**: lần login lại ở bước 4 trả 400 "Partner account is inactive", tức là cho người gọi biết tài khoản tồn tại và đang bị khoá. Tài liệu BE §5 đã liệt kê "login errors become uniform (no 'account not active' hint)" là việc đã lên kế hoạch, nên đây là thay đổi đã biết và có lịch, không phải defect.

#### PARTNER_API_AUTH_ACCESS_CONTROL_015
**Ghi chú (BLOCKED — không có endpoint, 2026-10-20):** Dự định chứng minh "role và partner được đọc từ database ở mỗi request, nên đổi role có hiệu lực ngay ở request kế tiếp" (tài liệu BE §1.2). Không thể chạy được: **không có route nào** để đổi role của partner user. OpenAPI không có `PATCH …/role`, cũng không có PATCH trên `/v1/sa/partner-users/{id}` hay `/v1/partner/directory/users/{id}`, và tài liệu BE §5 xếp "Change a partner user's role (`PATCH .../role`, SA and partner admin)" vào mục **Coming next — chưa ship**. Gỡ chặn khi route đó ship: đổi role của một user đang đăng nhập và assert ngay request kế tiếp đã mang quyền mới mà không cần login lại.

#### PARTNER_API_AUTH_ACCESS_CONTROL_016
**Mô tả:** Partner pending chưa được thẩm định, còn partner suspended đã bị dừng — không ai trong hai loại được nhận thêm prospect mới, vì một deal đã đăng ký là một quyền đòi commission trong tương lai. Luật này nằm ở route deal chứ không nằm trong token, nên được kiểm từ phía SA — vốn **không** bị chặn bởi 401 của partner: SA đăng ký thay cho một partner đang suspended cũng phải bị từ chối. Bản chất là negative; positive đối ứng là mọi TC deal đăng ký cho partner ACTIVE (vd PARTNER_API_DEAL_REGISTRATION_PIPELINE_001).
**Setup (tiền đề):** Một partner PENDING (seed, chưa duyệt), một partner SUSPENDED (seed, duyệt rồi deactivate — rule nằm ở route deal nên không cần user, không mời) và một billing plan đã publish.
**Các bước:**
1. Setup: một partner PENDING, một partner SUSPENDED và một plan.
   → Kỳ vọng: cả hai partner tồn tại đúng trạng thái đã nêu.
2. Đăng ký cho partner PENDING bị từ chối 403.
   → Kỳ vọng: `POST /v1/sa/deals` trả 403.
3. Đăng ký cho partner SUSPENDED bị từ chối 403.
   → Kỳ vọng: `POST /v1/sa/deals` trả 403.
**Teardown:** Xoá cả hai partner.
**Kỳ vọng tổng:** Cả partner pending lẫn suspended đều không đăng ký được deal.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105323); partner bị suspend không còn cần user (không mời). Trước đó: PASSED (2026-10-20). Cả hai trả 403 "Partner account is not active".

### API · DEAL_REGISTRATION_PIPELINE

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_001
**Mô tả test:** Happy-path đăng ký deal trên POST /v1/sa/deals — payload hợp lệ tạo một deal 'registered' với một cửa sổ bảo vệ.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một billing plan đã published và đọc currency của plan; dựng payload deal (đủ field, `currency` = currency của plan).
**Các bước:**
1. POST /v1/sa/deals với đủ field (partnerId, planId, dealType='referral', prospect*, ACV, currency, closeDate, notes) → đăng ký deal.
   → Expected: request đã gửi.
2. Verify deal được chấp nhận + lưu.
   → Expected: HTTP 201 (envelope statusCode 200); message thành công; _id do server cấp.
3. Verify MỌI field gửi đi được lưu (không bị đổi ngầm).
   → Expected: mọi field được echo; expectedCloseDate giữ đúng ngày đã yêu cầu.
4. Verify lifecycle.
   → Expected: status 'registered', có protectionExpiresAt, conflictStatus 'none'.
5. GET /v1/sa/deals/{id} (persistence).
   → Expected: trả về đúng deal, status 'registered'.
**Teardown:** xóa partner cha (deal không có endpoint delete).
**Expected (tổng):** Deal được đăng ký với mọi field lưu chính xác, cửa sổ bảo vệ mở, truy xuất được.
**Ghi chú:** PASSED (2026-10-20) — echo-check full-param + lifecycle + persistence (rule-6). Trước 2026-10-20 payload hardcode `currency: "USD"` bất kể plan, nên deal trên plan INR bị lưu và hiển thị là USD (deal 81C88370 hiện "USD 1,829,660.49"); nay gửi đúng currency của plan. `estimatedAcvCents` vẫn là số random: BE lưu ACV client gửi lên (BE xác nhận — wizard tính, BE chỉ lưu).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_002
**Mô tả test:** Đăng ký một reseller deal — billing model 'reseller' được lưu.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một billing plan đã published; dựng payload deal với dealType='reseller'.
**Các bước:**
1. POST /v1/sa/deals (đăng ký reseller deal).
   → Expected: được chấp nhận (HTTP 201, envelope statusCode 200) + _id do server cấp.
2. Verify billing model được lưu + field echo.
   → Expected: dealType lưu == 'reseller'; mọi field khác echo nguyên vẹn; expectedCloseDate giữ đúng ngày.
3. Verify lifecycle + truy xuất được (GET /v1/sa/deals/{id}).
   → Expected: status 'registered', có protectionExpiresAt; deal fetch về giữ dealType 'reseller'.
**Teardown:** xóa partner cha.
**Expected (tổng):** Reseller deal đăng ký; dealType='reseller' CHÍNH LÀ billing model được lưu (không có field riêng).
**Ghi chú:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_003
**Mô tả test:** Đăng ký một co-sell deal — co-sell metadata được lưu.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một billing plan đã published; dựng payload deal với dealType='co_sell'.
**Các bước:**
1. POST /v1/sa/deals (đăng ký co-sell deal).
   → Expected: được chấp nhận (HTTP 201, envelope statusCode 200) + _id do server cấp.
2. Verify co-sell metadata được lưu + field echo.
   → Expected: dealType lưu == 'co_sell'; mọi field khác echo nguyên vẹn; expectedCloseDate giữ đúng ngày.
3. Verify lifecycle + truy xuất được (GET /v1/sa/deals/{id}).
   → Expected: status 'registered', có protectionExpiresAt; deal fetch về giữ dealType 'co_sell'.
**Teardown:** xóa partner cha.
**Expected (tổng):** Co-sell deal đăng ký; dealType='co_sell' CHÍNH LÀ metadata được lưu. Split 70/30 được tính downstream (_011, blocked) — ngoài phạm vi ở đây.
**Ghi chú:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_004
**Mô tả test:** Deal protection: một partner thứ hai đăng ký cùng prospect bị flag là conflict.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo hai partner; chọn một billing plan đã published; dựng một prospect identity chung (name + email) dùng cho cả hai.
**Các bước:**
1. Partner 1 đăng ký deal trước.
   → Expected: deal A được chấp nhận, conflictStatus 'none' (chưa có deal trước đó).
2. Partner 2 đăng ký CÙNG prospect.
   → Expected: HTTP 201 (deal B vẫn được tạo, không bị từ chối); conflictStatus 'flagged'; conflictingDealIds chứa id của deal A.
3. GET /v1/sa/deals/{id} trên deal B.
   → Expected: conflictStatus vẫn 'flagged' (đã lưu).
**Teardown:** xóa cả hai partner.
**Expected (tổng):** Deal cross-partner cùng prospect được tạo nhưng bị flag đối với deal đầu tiên (xếp hàng chờ giải quyết conflict).
**Ghi chú:** PASSED. Khác với CÙNG partner đăng ký lại cùng prospect → hard 400 duplicate (_022).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_005
**Mục đích:** CRON — protection hết hạn với activity gần đây → tự động gia hạn cửa sổ bảo vệ một lần.
**Ghi chú (BLOCKED):** Không có API surface. Đây là một job nền theo lịch (CRON) — auto-extension của protection kích hoạt theo timer của server khi một deal có activity gần đây sát lúc hết hạn. Không có endpoint để trigger theo yêu cầu và không có cách tua nhanh đồng hồ một cách deterministic từ test, nên hiệu ứng không quan sát được trong một lần chạy test. Xem lại nếu BE expose một hook "run job" thủ công / time-travel. (P1 / Critical trong plan.)

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_006
**Mục đích:** CRON — protection hết hạn mà KHÔNG có hoạt động gần đây → deal expire.
**Ghi chú (BLOCKED):** Job CRON theo thời gian (quét protection-expiry). Khi cửa sổ bảo vệ (theo tier: 60d Select / 90d Advanced / 120d Premier) trôi qua mà KHÔNG có hoạt động → deal phải chuyển 'expired'. Không có endpoint trigger job on-demand và không có test clock trên staging → không tua tới mốc hết hạn được và không chạy sweep theo yêu cầu, nên không quan sát được transition. Unblock khi BE expose trigger "run protection-expiry job" thủ công hoặc test clock / backdate protectionExpiresAt.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_007
**Mục đích:** CRON — deal đã auto-extend 1 lần thì KHÔNG được auto-extend lần 2 (cap).
**Ghi chú (BLOCKED):** Job CRON theo thời gian. Verify "không auto-extend lần 2" cần 1 deal đã auto-extend 1 lần (kết quả của _005) VÀ thêm 1 chu kỳ hết hạn nữa — cả hai đều cần job protection-expiry chạy + control clock để tới mốc hết hạn thứ 2, đều không có trên staging. Phụ thuộc _005. Unblock khi BE expose trigger job thủ công hoặc test clock / backdate.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_008
**Mô tả test:** Duyệt một deal đã registered (POST /v1/sa/deals/{id}/approve): status → approved, reviewer được đóng dấu; kỳ vọng có rate + rate-table version.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; đăng ký một deal; xác nhận status 'registered'.
**Các bước:**
1. Duyệt deal đã registered (reviewNotes='QA-AUTO approve').
   → Expected: được chấp nhận (HTTP 201, envelope statusCode 200); status 'approved'.
2. Verify reviewer được đóng dấu.
   → Expected: có reviewedAt + reviewedBy.
3. Verify rate + rate-table version được đóng dấu (theo plan).
   → Expected: có rate + rateTableVersion trong response. **Hiện FAIL** — cả hai đều không được expose.
**Teardown:** xóa partner cha.
**Expected (tổng):** Deal được duyệt + reviewer đóng dấu; việc đóng dấu rate / rate-table-version chờ BE.
**Ghi chú:** PASSED — verify lại 2026-08-10 (TC 2060208); trước đây FAILED có chủ đích (`be_gap`, **BUG-API-002**, nay đã Closed). Marker `be_gap` đã gỡ, TC quay lại trong merge gate. Gap gốc, giữ lại để tra cứu: rate/rateTableVersion KHÔNG có trong response của deal API và không có commission nào được tạo khi approve. Xác nhận với BE: đóng dấu nội bộ (không serialize) / stage khác (deal win) / chưa implement.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_009
**Mô tả test:** Giải quyết conflict của một deal bị flag (POST /v1/sa/deals/{id}/resolve-conflict): decision + reasoning được đóng dấu và bất biến.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo hai partner; cả hai đăng ký CÙNG prospect nên deal thứ hai (deal B) là 'flagged'.
**Các bước:**
1. Giải quyết conflict (decision='resolved_for_partner', reasoning) — decision + reasoning được đóng dấu.
   → Expected: HTTP 201 (envelope statusCode 200); conflictStatus='resolved_for_partner'; conflictResolution{decision, reasoning, resolvedBy, resolvedAt} được đóng dấu và khớp với cái đã gửi.
2. Bất biến: một resolve lần hai với decision/reasoning khác.
   → Expected: bị từ chối (4xx); message giải thích deal không còn ở trạng thái conflict FLAGGED.
3. Đọc lại GET /v1/sa/deals/{id}.
   → Expected: decision + reasoning vẫn là bản gốc (không đổi) — bất biến.
**Teardown:** xóa cả hai partner.
**Expected (tổng):** Conflict được giải quyết một lần; decision + reasoning là bất biến.
**Ghi chú:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_010
**Mô tả test:** Duyệt một deal phát ra một event partner.deal.approved (trigger CRM-sync).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; đăng ký một deal (status 'registered').
**Các bước:**
1. Duyệt deal.
   → Expected: status 'approved'.
2. Verify một event 'deal approved' được publish vào audit log (GET /v1/sa/audit-logs, retry tối đa 3× cho eventual consistency).
   → Expected: một event mà action đề cập deal + approve tham chiếu deal id này, và `after.status == 'approved'` (ghi lại transition registered→approved).
**Teardown:** xóa partner cha.
**Expected (tổng):** Event deal-approved được publish. Việc cập nhật owner/stage CRM là một service downstream (connectors/CRM Integration), ngoài phạm vi.
**Ghi chú:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_011
**Ghi chú (BLOCKED):** Chưa automate — trước đây bị gán nhầm PASSED/Auto=YES (false-green), sửa lại thành BLOCKED. Split co-sell 70/30 được tính DOWNSTREAM; tại thời điểm register deal record không mang field split (verify qua _003) và không có API để đọc split đã tính, nên không thể assert default 70/30. Cùng họ phụ thuộc với _012. Unblock khi BE expose split đã tính (hoặc một API tính-split).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_012
**Ghi chú (BLOCKED):** Phụ thuộc engine tính split co-sell (feature _011), vốn ở downstream và không expose thành API — không có endpoint để submit một override split co-sell, nên rule "override tại/dưới $100K ACV không được chấp nhận" không thể thực thi (threshold là TRÊN $100K ACV). Unblock khi BE expose API split-override.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_013
**Mô tả test:** Giải quyết deal FLAGGED CHO partner của nó (decision=resolved_for_partner, viện dẫn xác nhận của prospect) khiến deal đó thành winner và tự động lật deal conflict thành loser; cả hai giữ status 'registered'.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo hai partner; cả hai đăng ký CÙNG prospect (name+email) → deal A (đầu) + deal B (thứ hai, flagged).
**Các bước:**
1. Giải quyết deal B đã flag CHO partner của nó (decision='resolved_for_partner', reasoning viện dẫn xác nhận của prospect).
   → Expected: HTTP 201 (envelope statusCode 200); deal B conflictStatus='resolved_for_partner'; conflictResolution được ghi.
2. Kiểm tra deal conflict A (GET by id) — tự động lật thành loser.
   → Expected: deal A conflictStatus='resolved_against_partner'.
3. Đọc lại winner deal B (GET by id) — kết quả bền vững.
   → Expected: deal B vẫn 'resolved_for_partner' và status 'registered'.
**Teardown:** xóa cả hai partner.
**Expected (tổng):** partner được xác nhận thắng conflict và deal kia bị lật thành loser.
**Ghi chú:** PASSED. Tính bất biến của decision/reasoning được cover bởi _009; input resolve negative bởi _029.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_014
**Ghi chú (BLOCKED):** Không có API surface riêng. resolve-conflict (POST /v1/sa/deals/{id}/resolve-conflict) là một quyết định thủ công của SA (enum resolved_for_partner|resolved_against_partner); nó không nhận tín hiệu "prospect unreachable" và không áp dụng tiebreaker "first-registered-wins" tự động. Con đường thực thi duy nhất (SA thủ công resolve cho deal sớm hơn) về mặt cơ học giống hệt _013 → không có gì khác biệt để assert. Unblock nếu BE implement một tiebreaker tự động; ngược lại đã được _013 cover.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_015
**Ghi chú (BLOCKED):** Phụ thuộc hạ tầng tenant-provisioning + commission không tiếp cận được từ test domain này. Verify "không đăng ký → không attribution/commission" cần POST /internal/tenants/provision (internal-only), đọc tenant.attribution.partnerId == null, assert không có dòng partner_commissions, và xác nhận không có event blazeup.partner.commission.earned — không cái nào expose cho QA ở đây. Negative companion của PARTNER_API_006 (§3 Scenario I). Unblock khi endpoint provisioning + việc verify commission/event khả dụng.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_016
**Mô tả test:** SA gia hạn thủ công cửa sổ bảo vệ của một deal đã registered (POST /v1/sa/deals/{id}/extend-protection, body addedDays + reasoning).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một plan đã published; đăng ký một deal và lấy protectionExpiresAt hiện tại (expiry cũ).
**Các bước:**
1. SA gia hạn cửa sổ bảo vệ (addedDays=30 + reasoning).
   → Expected: được chấp nhận (HTTP 201, envelope statusCode 200); message xác nhận việc gia hạn.
2. Verify cửa sổ dời về sau đúng số ngày yêu cầu.
   → Expected: protectionExpiresAt mới > cũ; delta ĐÚNG BẰNG 30 ngày; deal vẫn 'registered'.
3. Verify cửa sổ mới bền vững (GET /v1/sa/deals/{id}).
   → Expected: protectionExpiresAt đã lưu == giá trị đã gia hạn.
**Teardown:** xóa partner cha.
**Expected (tổng):** Gia hạn thủ công của SA đẩy cửa sổ bảo vệ ra đúng số ngày yêu cầu.
**Ghi chú:** PASSED. Cửa sổ gia hạn đúng addedDays tính từ expiry CŨ (vd +30d: 2026-08-29 → 2026-09-28). Plan mô tả đây là một request partner xếp hàng, nhưng endpoint đã implement là một gia hạn TRỰC TIẾP của SA (áp dụng ngay) — xác nhận với BE xem có một flow request-partner xếp hàng riêng cũng được kỳ vọng không.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_017
**Ghi chú (BLOCKED):** Cần một đồng hồ 90 ngày mà staging không cung cấp được. "Đăng ký lại một prospect đã thua conflict được chấp nhận sau 90 ngày (khi chưa có close)" cần một deal thua conflict mà thời điểm thua đã 90+ ngày; createdAt/lostAt do server cấp và không thể backdate, và không có test clock/fast-forward. Negative companion ("từ chối đăng ký lại TRƯỚC 90 ngày") CÓ THỂ build ngay bây giờ như một TC riêng. Unblock khi BE cung cấp một test clock hoặc backdating.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_018
**Mô tả test:** SA đánh dấu deal approved là won (POST /v1/sa/deals/{id}/win, WinDealDto = intake tenant-provisioning): status → 'won', lưu actualAcvCents + intake, phát event partner.deal.won (tenant provisioning + commission là downstream/async).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo partner; register deal; approve (status 'approved'); build win intake (companyWebsite, industry, admin*, tenantDomain, region, billingCycle, actualAcvCents…).
**Các bước:**
1. Đánh dấu deal approved là won (capture intake tenant-provisioning).
   → Expected: accepted (HTTP 201, envelope statusCode 200); status 'won'; có message.
2. Verify deal won lưu actualAcvCents + các field intake đã gửi.
   → Expected: actualAcvCents echo; companyWebsite/industry/adminFirstName/adminLastName/tenantDomain lưu như gửi.
3. Verify phát event audit 'partner.deal.won' (approved → won).
   → Expected: một entry (action 'partner.deal.won') cho deal này với after.status == 'won'.
4. Verify status won bền vững (GET /v1/sa/deals/{id}).
   → Expected: status 'won', actualAcvCents persist.
**Teardown:** xóa partner cha.
**Expected (tổng):** Deal approved chuyển 'won' với intake được lưu và phát won-event; tenant provisioning + commission là downstream (async — commission không xuất hiện sync trong /v1/sa/commissions), ngoài phạm vi.
**Ghi chú:** PASSED. Approve giờ yêu cầu `planId` (ApproveDealDto đổi — client auto-resolve). Win message: "Deal marked as won; tenant provisioning kicked off". Đối trọng negative/illegal-state là _034.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_019
**Mô tả test:** SA đánh dấu một deal đã approved là lost (POST /v1/sa/deals/{id}/lose). Lose yêu cầu deal phải 'approved' trước.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một plan; đăng ký một deal và approve nó (status 'approved').
**Các bước:**
1. Đánh dấu deal là lost (notes).
   → Expected: được chấp nhận (HTTP 201, envelope statusCode 200); status thành 'lost'.
2. Verify status lost bền vững (GET /v1/sa/deals/{id}).
   → Expected: deal fetch về status vẫn 'lost' (đọc lại tối đa 5 lần, cách nhau 1 giây).
**Teardown:** xóa partner cha.
**Expected (tổng):** Một deal approved chuyển sang 'lost' (thông báo partner là downstream, ngoài phạm vi).
**Ghi chú:** PASSED. Đối trọng negative/illegal-state là _032. Từ 2026-10-27 bước 2 poll: response lose đã ghi 'lost' nhưng dữ liệu được lưu khoảng 1 giây sau (run_20261027_000201: GET 0,3 giây sau 201 đọc ra 'approved', `closedAt` ghi lúc 0,95 giây sau; fail 3/7 lần chạy 2026-10-20…27). QA chấp nhận là eventual consistency, không log bug.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_020
**Mô tả test:** SA lấy một deal đơn theo id (GET /v1/sa/deals/{id}) — full record.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một plan; đăng ký một deal và lấy id.
**Các bước:**
1. GET deal theo id.
   → Expected: HTTP 200 (envelope statusCode 200); id trả về khớp deal yêu cầu.
2. Verify full record.
   → Expected: có đủ field bắt buộc (partnerId, dealType, prospectName, prospectCountry, estimatedAcvCents, status, protectionExpiresAt, conflictStatus); status 'registered'; không lộ field nhạy cảm nào (password/token/secret).
**Teardown:** xóa partner cha.
**Expected (tổng):** Get-by-id trả về full record đúng của deal, không lộ field nhạy cảm.
**Ghi chú:** PASSED. Đối trọng negative (ghost/malformed id) là _031.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_021
**Mô tả test:** Đối trọng negative của register (_001): mọi payload không hợp lệ/thiếu phải bị từ chối với 4xx + một message mô tả và không tạo deal nào. Tất cả case đều chạy (thu thập failure) để một gap không bao giờ che các gap khác.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một plan đã published (payload baseline hợp lệ). Chứng minh FK-absence (rule 3): GET ghost planId 'no-such-plan-qa' và assert nó trả 4xx (thực sự không tồn tại) trước khi dùng bên dưới.
**Các bước:** (mỗi case = một POST /v1/sa/deals với payload baseline bị mutate; kỳ vọng 4xx + gợi ý message)
1. Thiếu partnerId → 4xx, message đề cập "partner".
2. Thiếu dealType → "dealtype must be one of".
3. dealType không hợp lệ ('wholesale') → "dealtype must be one of".
4. Thiếu prospectName → "prospectname".
5. Thiếu prospectCountry → "prospectcountry".
6. prospectEmail không hợp lệ ('not-an-email') → "must be an email".
7. Thiếu estimatedAcvCents → "estimatedacvcents".
8. ACV âm (-100) → "must not be less than".
9. Thiếu expectedCloseDate → "iso 8601".
10. Định dạng ngày sai ('31-12-2026') → "iso 8601".
11. Ghost partnerId (000000000000000000000000) → "not found".
12. Ghost planId ('no-such-plan-qa', đã verify không tồn tại ở trên) → **404**, message đề cập "plan".
**Teardown:** xóa partner cha (gỡ mọi deal vô tình tạo bởi gap planId).
**Expected (tổng):** Mọi payload register không hợp lệ bị từ chối với một message rõ ràng và không tạo deal nào; planId nên được validate với catalog.
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap (case 12): một planId không tồn tại giờ bị từ chối với **404** (trước đây được chấp nhận 201). Cả 12 case đều pass. Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_022
**Mô tả test:** Đối trọng idempotency/duplicate của _001: CÙNG partner đăng ký CÙNG prospect hai lần bị từ chối (không có deal thứ hai).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một plan đã published; dựng một prospect identity duy nhất dùng lại cho cả hai lần register.
**Các bước:**
1. Lần register đầu của partner thành công.
   → Expected: HTTP 201, id do server cấp, conflictStatus 'none'.
2. CÙNG partner đăng ký lại CÙNG prospect (name+email).
   → Expected: HTTP 400, message chứa "already exists".
3. Verify không có deal thứ hai được tạo (soi body response bị từ chối).
   → Expected: không có deal id (_id/id) trong body — hard reject, không phải path flagged.
**Teardown:** xóa partner cha.
**Expected (tổng):** Duplicate cùng-partner là một hard 400 reject; khác với _004 (một partner KHÁC → 201 + conflictStatus 'flagged').
**Ghi chú:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_028
**Mô tả test:** Đối trọng negative của _008 (approve): ba target approve bất hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng (không bao giờ thành công ngầm). Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; đăng ký một deal và approve nó (status 'approved') để case illegal-transition có target.
**Các bước:** (mỗi case = một POST /v1/sa/deals/{id}/approve)
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → **404** Not Found, message "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Deal đã approved (illegal transition) → **400** 'cannot transition' (409 Conflict sẽ chính xác hơn, nhưng 400 được chấp nhận).
**Teardown:** xóa partner cha.
**Expected (tổng):** Id không tồn tại → 404; malformed id → 400; illegal transition → 400/409. Không bao giờ 5xx.
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap ghost-id (case 1): một id đúng định dạng nhưng không tồn tại giờ trả **404** "not found" (trước là 400). Cả 3 case đều pass. Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_029
**Mô tả test:** Đối trọng negative của _009 (resolve-conflict): sáu input không hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; đăng ký một deal (status 'registered', conflictStatus 'none' — một target non-flagged).
**Các bước:** (mỗi case = một POST /v1/sa/deals/{id}/resolve-conflict)
1. Enum decision không hợp lệ ('whatever') → **400** 'decision must be one of'.
2. Thiếu decision → **400** 'decision must be one of'.
3. Thiếu reasoning → **400** message đề cập "reasoning".
4. Malformed id ('not-an-id') → **400** 'invalid id'.
5. Deal non-flagged (illegal state) → **400** message đề cập "flagged" (409 Conflict sẽ chính xác hơn, nhưng 400 được chấp nhận).
6. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → **404** Not Found, message "not found".
**Teardown:** xóa partner cha.
**Expected (tổng):** Lỗi validation/format/state → 400; id không tồn tại → 404. Không bao giờ 5xx.
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap ghost-id (case 6): một id đúng định dạng nhưng không tồn tại giờ trả **404** "not found" (trước là 400). Cả 6 case đều pass. Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_030
**Mô tả test:** Đối trọng negative của _016 (extend-protection): tám input không hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng. BE validate body TRƯỚC khi lookup deal, nên các case field tự chứng minh trên một ghost id (không cần deal thật). Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** không có — các case nhắm trực tiếp vào một ghost/malformed id (validation body chạy trước; không phụ thuộc sa-plans).
**Các bước:** (mỗi case = một POST /v1/sa/deals/{id}/extend-protection)
1. Thiếu addedDays → **400** message "addeddays".
2. Thiếu reasoning → **400** message "reasoning".
3. addedDays = 0 → **400** "less than 1".
4. addedDays âm → **400** "less than 1".
5. addedDays quá max (181) → **400** "greater than 180".
6. addedDays không phải số ('abc') → **400** message "addeddays".
7. Malformed id ('not-an-id') → **400** "invalid id".
8. Ghost deal id (body hợp lệ, đúng định dạng nhưng không tồn tại) → **404** Not Found, message "not found".
**Expected (tổng):** Validation body / boundary / format / malformed → 400; id không tồn tại → 404. Không bao giờ 5xx. Ràng buộc spec: addedDays ∈ 1..180; reasoning bắt buộc + không rỗng.
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap ghost-id (case 8): một id đúng định dạng nhưng không tồn tại giờ trả **404** "not found" (trước là 400). Cả 8 case đều pass. Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_031
**Mô tả test:** Đối trọng negative của _020 (get-by-id): hai ngữ nghĩa từ chối riêng biệt — một malformed id là bad request (400), một ghost id là missing resource (404). Tự chứng minh; GET → không lo idempotency. Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/deals/{id}; kỳ vọng code + gợi ý message, không bao giờ 5xx)
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → **404** Not Found, message đề cập "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message đề cập "invalid id".
**Expected (tổng):** Một malformed id → 400; một id đúng định dạng nhưng không tồn tại → 404. Không bao giờ 5xx, không trả record.
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap ghost-id (case 1): một id đúng định dạng nhưng không tồn tại giờ trả **404** "not found" (trước là 400, status mâu thuẫn message). Cả 2 case đều pass. Đây là TC root-cause của lỗ hổng ghost→404 mang tính hệ thống. Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_032
**Mô tả test:** Đối trọng negative của _019 (lose): ba target lose bất hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng (không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; đăng ký một deal (status 'registered', CHƯA approved — lose yêu cầu 'approved').
**Các bước:** (mỗi case = một POST /v1/sa/deals/{id}/lose)
1. Deal registered (illegal transition — chưa approved) → **400** 'cannot transition' (409 Conflict sẽ chính xác hơn, nhưng 400 được chấp nhận ở đây).
2. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → **404** Not Found, message "not found".
3. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
**Teardown:** xóa partner cha.
**Expected (tổng):** Illegal transition → 400/409; malformed id → 400; id không tồn tại → 404. Không bao giờ 5xx.
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap ghost-id (case 2): một id đúng định dạng nhưng không tồn tại giờ trả **404** "not found" (trước là 400). Cả 3 case đều pass. Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_033
**Mô tả test:** Đối trọng idempotency của _016 (extend-protection): một gia hạn lặp lại là CỘNG DỒN, không phải no-op hay cap.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một plan; đăng ký một deal và lấy protectionExpiresAt (exp0).
**Các bước:**
1. Gia hạn lần đầu (+30 ngày).
   → Expected: exp1 == exp0 + 30d.
2. Gia hạn lần hai (+30 ngày) — hành vi lặp.
   → Expected: HTTP 200; exp2 == exp1 + 30d (cộng dồn từ expiry hiện tại); deal vẫn 'registered'.
3. Verify tổng cửa sổ bền vững (GET /v1/sa/deals/{id}).
   → Expected: cửa sổ đã lưu == exp0 + 60d (2×addedDays).
**Teardown:** xóa partner cha.
**Expected (tổng):** extend-protection là một action mutating có tham số — lặp lại là cộng dồn theo thiết kế (không phải một no-op idempotent, không bị cap). Mỗi lần gọi cũng được ghi vào protectionExtensions[].
**Ghi chú:** PASSED. Probe theo rule 8 (mutating action ≠ POST-create): hành vi là cộng dồn (exp0 +30 → +30 = +60). BE đóng dấu mỗi lần gia hạn vào protectionExtensions[] (extendedBy/at, previous/newExpiresAt, addedDays, trigger, reasoning).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_034
**Mô tả test:** Đối trọng negative của _018 (win): illegal transition + id sai bị từ chối đúng code; required intake fields của DTO cũng nên được enforce. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo partner; mỗi case required-field dùng 1 approved deal mới (win thành công tiêu thụ deal).
**Các bước:** (mỗi case = một POST /v1/sa/deals/{id}/win)
1. Missing companyWebsite → kỳ vọng **400** (required). **Hiện FAIL** — BE trả 201 (won).
2. Missing industry → kỳ vọng **400**. **Hiện FAIL** — BE trả 201.
3. Missing adminFirstName → kỳ vọng **400**. **Hiện FAIL** — BE trả 201.
4. Missing adminLastName → kỳ vọng **400**. **Hiện FAIL** — BE trả 201.
5. Win deal non-approved (registered) → **400** 'cannot transition'.
6. Ghost deal id (đúng định dạng, không tồn tại) → **404** 'not found'. (Win trả 404 đúng ở đây.)
7. Malformed deal id ('not-an-id') → **400** 'invalid id'.
8. Re-win một deal đã won → **400** 'cannot transition from won to won' (repeat bị từ chối; mutating action, không phải create).
**Teardown:** xóa partner cha.
**Expected (tổng):** Missing required intake → 400; non-approved/already-won → 400; ghost id → 404; malformed id → 400.
**Ghi chú:** PASSED 2026-11-04 (TC 2060234). Từ 2026-11-03 lúc win BE kiểm lại số seat của deal so với plan: vượt giới hạn thì trả 422 "This plan does not support overage — max 50 seats". Data factory sinh 10–5000 seat nên bước win ở setup của bước 8 fail ngẫu nhiên (và case 1–4 có thể pass nhờ 422 đó chứ không phải nhờ kiểm field bắt buộc); nay sinh 10–50. FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-020**). Gap (case 1–4): WinDealDto khai companyWebsite/industry/adminFirstName/adminLastName là required, nhưng BE nhận win khi thiếu bất kỳ/tất cả (kể cả empty body → 201, deal won) — required-intake validation không được enforce. Case 5–8 đúng (lưu ý: win trả 404 cho ghost id, khác các SA endpoint khác). Confirm với BE.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_035
**Mô tả:** SA liệt kê deal: GET /sa-partners-api/v1/sa/deals trả danh sách deal toàn hệ, và **mọi filter đều thực sự thu hẹp** — partnerId, status, dealType, limit.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET danh sách với limit=5.
   → Kỳ vọng: HTTP 200; envelope {statusCode, data[], total, message}; total là int > 0; tối đa 5 dòng.
2. Lọc theo partnerId.
   → Kỳ vọng: mọi dòng thuộc đúng partner đó, và deal tạo ở setup có mặt.
3. Kiểm dòng deal.
   → Kỳ vọng: có _id/partnerId/dealType/status/prospectName/createdAt; status thuộc enum (registered|approved|in_progress|won|lost|expired|rejected); dealType thuộc (referral|reseller|co_sell); không có key password/token/secret/credential.
4. Lọc theo status.
   → Kỳ vọng: mọi dòng mang đúng status đó.
5. Lọc theo dealType.
   → Kỳ vọng: mọi dòng mang đúng type đó.
6. So limit=1 với limit=50.
   → Kỳ vọng: đúng 1 dòng, và `total` **không đổi** — nó đếm cả tập kết quả, không phải trang.
**Teardown:** không có — deal vừa đăng ký ở lại partner dùng chung.
**Kỳ vọng tổng thể:** danh sách deal SA đúng cấu trúc và mọi filter đều thu hẹp kết quả.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Viết nhắm vào một kiểu lỗi cụ thể: **filter được nhận rồi bị bỏ qua**. BUG-API-023 chính là như vậy trên `/directory/users/{userId}/deals`, nên ở đây mỗi filter đều được assert là **thu hẹp**, chứ không chỉ assert trả 200.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_036
**Mô tả:** Bản negative của _035: giá trị ngoài enum, id sai định dạng, phân trang sai, và một id đúng định dạng nhưng không khớp gì.
**Điều kiện tiên quyết:** Không có — chỉ đọc.
**Các bước:**
1. status='bogus', rồi dealType='bogus'.
   → Kỳ vọng: HTTP 400 cả hai, body liệt kê đủ giá trị hợp lệ.
2. partnerId='not-an-id'.
   → Kỳ vọng: HTTP 400.
3. limit=-1, limit=0, page='abc'.
   → Kỳ vọng: HTTP 400 cả ba — kích thước trang vô nghĩa phải bị từ chối, không bao giờ thành **không giới hạn**.
4. partnerId=<id ma, đúng định dạng>.
   → Kỳ vọng: HTTP 200 với total=0 — kết quả rỗng không phải là lỗi.
**Dọn dẹp:** không.
**Kỳ vọng tổng thể:** mọi filter không hợp lệ bị từ chối bằng 4xx nêu rõ vấn đề, và kết quả rỗng được phân biệt với lỗi.
**Ghi chú:** FAILED có chủ đích ở bước 3 — **BUG-API-025**. `limit=-1` **có** bị từ chối bằng 400, tức guard tồn tại; nhưng `limit=0` và `page='abc'` lọt qua và endpoint trả 200 kèm **toàn bộ 1406 dòng trong một trang**. Ảnh hưởng là **dump nguyên bảng mỗi request**, không chỉ là thiếu validate. Bước 1, 2, 4 đều pass. Nên kiểm xem các endpoint list khác có dùng chung guard này không.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_037
**Mô tả:** SA remediation POST /sa-partners-api/v1/sa/deals/{id}/link-tenant, đi qua từng guard một. Mỗi case gửi payload hợp lệ ở mọi mặt khác, nên lỗi chỉ có thể đến từ guard đang test.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Link một deal vẫn đang `registered`.
   → Mong đợi: 4xx — chỉ deal đã won mới có tenant để link.
2. Link deal WON với tenantId không tồn tại.
   → Mong đợi: 4xx nêu rõ tenant không biết.
3. Link với tenantId = tenant nền tảng `blazeup-platform`, rồi với reason 9 ký tự.
   → Mong đợi: HTTP 400 cả hai — DTO có @NotEquals(PLATFORM_TENANT_ID) và bắt reason 10-500 ký tự.
4. Link với goLiveAt ở tương lai, trước `closedAt`, và không phải date.
   → Mong đợi: HTTP 400 mỗi lần — goLiveAt là mốc neo tính commission.
5. Link bằng deal id ma, rồi id sai định dạng.
   → Mong đợi: 4xx cả hai, không bao giờ 5xx.
6. Đọc lại deal WON.
   → Mong đợi: `wonTenantId` và `provisioningState` **y nguyên** như ngay sau khi win (mốc chụp lúc setup) — không lệnh bị từ chối nào làm chúng thay đổi.
**Teardown:** không có — hai deal ở lại (một deal WON, tạo một tenant thật gắn với partner Referral).
**Mong đợi (tổng thể):** mọi link không hợp lệ đều bị từ chối và không lần nào ghi gì cả.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED (2026-10-20, run_20261020_163754) sau hai lần sửa phía test, cả hai đều do provisioning **bắt đầu chạy thật** trên staging hôm đó. (1) Bước 6 từng assert deal won **chưa có** `wonTenantId` và vẫn `awaited` — tiền đề từ hồi provisioning kẹt. Giờ chính lệnh win **tự provision tenant**, ngay trong lúc gọi `/win`: run_20261020_160508 tạo tenant 000371 "QA-AUTO LinkTenant Co" (đúng companyName của TC này) lúc 16:07:37, **trước khi** `/win` trả về và trước lệnh link đầu tiên — nên fail lúc đó là do test, không phải guard nào lén ghi. Bước 6 giờ so với mốc đọc ngay sau win. (2) Win intake gửi `adminEmail` **cố định**; khi provisioning chạy thật, email admin trùng bị từ chối 409 "[EMAIL_CONFLICT] The admin email is already used by another tenant", nên giờ email unique theo từng lần chạy. Lịch sử trước đó: FAILED ở setup suốt 2026-10 vì BUG-API-043 (nay đã CLOSE); trước 2026-10-14 setup còn tự dựng tenantDomain có dấu chấm. **Chỉ có negative, vì bắt buộc**: link thành công cần một tenant thật, chưa ai nhận, đã provision — automation không được mượn (Guard 7). Bước 6 là bước mà các bước khác không phủ được — một guard trả lỗi mà vẫn ghi còn tệ hơn không có guard.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_038
**Mô tả:** Đây là mục đích của PR #148. Trước đó BE nhận `currency` rồi vứt đi, nên mọi `estimatedAcvCents` đều bị đọc là đô la Mỹ — một deal 2,4 tỷ VND bị tính thành 2,4 tỷ USD và đẩy partner lên tier cao nhất. Sau đó BUG-API-051 phát hiện điều ngược lại: currency của client được lưu thay cho currency của plan. Từ đợt đổi contract ngày 2026-10-20, **plan quyết định**: deal dùng catalog plan được đăng ký mà **không gửi** `currency`, và nhận currency của plan; còn một `currency` gửi kèm `planId` thì **bị từ chối thẳng** — dù khớp với plan hay không — nên client không còn cách nào ghi đè plan. Kiểm trên response tạo, theo id và trong danh sách, vì một giá trị đúng lúc tạo mà sai lúc đọc thì với UI cũng hỏng như nhau. Chạy hết các case và gom lỗi.
**Setup (tiền đề):** Một partner active đã seed + một billing plan đã publish + currency của plan đó.
**Các bước:**
1. Setup: partner active + plan đã publish + currency của nó.
   → Kỳ vọng: partner ở trạng thái ACTIVE để đăng ký được deal; biết được currency của plan (vd `INR`).
2. Deal dùng catalog plan được lưu theo currency **của plan**.
   → Kỳ vọng: đăng ký có `planId` và **không** có `currency` thì body 201 lưu đúng mã của plan (vd `INR`).
3. Currency gửi kèm catalog plan bị từ chối, khớp hay không cũng vậy.
   → Kỳ vọng: gửi đúng mã của plan, cùng mã đó viết thường + có khoảng trắng, và từng mã khác trong USD / VND / INR — mỗi lần đều kèm `planId` — đều bị từ chối 400 "An existing plan already sets the billing cycle and currency".
4. Đọc deal ra vẫn đúng mã đó.
   → Kỳ vọng: `GET /v1/sa/deals/{id}` trả về currency của plan.
5. Bề mặt danh sách cũng mang theo.
   → Kỳ vọng: deal xuất hiện trong danh sách với currency của plan — list và detail không bao giờ lệch nhau.
**Teardown:** `created_resources` đánh dấu từng deal là lost; partner đã seed do fixture của nó xoá.
**Kỳ vọng tổng:** Deal dùng catalog plan được lưu theo currency của plan, và client không ghi đè được.
**Ghi chú (PASSED — BUG-API-051 đã CLOSE, 2026-10-20 run_20261020_162615):** Cả năm bước **PASS** trên contract mới: deal lấy `INR` từ plan mà không cần gửi currency, và mọi currency client gửi kèm `planId` đều bị từ chối 400. BUG-API-051 (lưu currency của client thay cho của plan) **không còn tái hiện** — triage báo RESOLVED; BUG-API-051 sau đó đã được CLOSE trong tracker và marker `be_gap` đã gỡ. Lịch sử: PASSED 2026-10-15 dưới dạng "lưu = gửi, đã chuẩn hoá"; được viết lại sớm hơn trong ngày 2026-10-20 để kỳ vọng currency của plan (FAILED, BUG-API-051); rồi re-scope ngay trong ngày sau khi BE chuyển từ **bỏ qua** sang **từ chối** currency client gửi kèm catalog plan.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_039
**Mô tả:** Negative đối ứng của _038 — guard hồi quy cho **hai defect riêng biệt**, cả hai đã fix 2026-11-02 (PR #205). Mã không phải **đúng ba chữ cái** thì không bị từ chối: BE trả 201 và lưu deal **không có currency nào cả** (**BUG-API-048**). Còn mã **đúng** ba chữ cái thì được nhận nguyên xi, nên `ABC` thành một loại tiền (**BUG-API-049**) dù `CreateDealDto` ghi field này là ISO 4217. Kiểu nào thì số tiền cũng mất đơn vị dùng được — đúng loại lỗi mà PR #148 sinh ra để dẹp. Hai điều ở đây **đúng** và được assert như vậy: khoá bị **vắng mặt** chứ không phải null (để UI phân biệt "không rõ" với giá trị thật), và chuỗi rỗng bị từ chối 400 đúng cách. Chạy hết các case và gom lỗi.
**Setup (tiền đề):** Một partner active đã seed + một plan module, để mỗi deal được đăng ký trên **custom plan** (`isCustomPlan: true`, plan inline). Từ 2026-10-20 đây là đường **duy nhất** còn nhận `currency` — trên catalog plan mọi mã đều bị từ chối vì plan sở hữu currency, khiến TC này pass vì sai lý do.
**Các bước:**
1. Setup: partner active + một plan module (custom plan).
   → Kỳ vọng: partner ACTIVE và chọn được một module từ `GET /sa-plans-api/v1/billing-plans/plan-modules`.
2. Mã sai định dạng **không được** chấp nhận.
   → Kỳ vọng: `US`, `usd1`, `$`, `U$D`, `USDD` đều bị từ chối 400, không được âm thầm bỏ qua.
3. Ba chữ cái **không đồng nghĩa** với một loại tiền có thật.
   → Kỳ vọng: `ABC`, `XYZ`, `QQQ` đều bị từ chối 400 — `CreateDealDto` ghi field này là ISO 4217, nên chỉ kiểm hình dạng là chưa đủ.
4. Khi bị bỏ, khoá phải **vắng mặt**, không bao giờ null.
   → Kỳ vọng: nếu BE vẫn bỏ mã, `currency` biến mất hẳn khỏi body — null sẽ bị mọi phép kiểm truthiness đơn giản đem đi format như một loại tiền.
5. Currency rỗng bị từ chối thẳng.
   → Kỳ vọng: `currency: ""` trả 400 — đây là field bắt buộc của `CreateDealDto`.
**Teardown:** `created_resources` đánh dấu các deal đã tạo là lost; partner do fixture xoá.
**Kỳ vọng tổng:** Mọi mã tiền tệ không hợp lệ đều bị từ chối, chứ không bị âm thầm bỏ qua hay nhận nguyên xi.
**Ghi chú (PASSED 2026-11-02, run_20261102_130335 — BUG-API-048 + BUG-API-049 ĐÃ FIX bởi PR #205, cả hai đã CLOSE):** trên custom plan cả chín mã sai (`US`, `usd1`, `$`, `U$D`, `USDD`, `ABC`, `XYZ`, `QQQ`, `""`) đều trả 400 "currency must be a valid ISO 4217 currency code (for example USD)". Mã hợp lệ vẫn được nhận (probe 2026-11-02, custom plan): `USD` → USD, `" usd "` → USD, `vnd` → VND, `INR` → INR, đều 201 — nên bản fix không phải kiểu chặn hết. Bước 4 giờ đi nhánh "BE từ chối 'US'": không còn đường drop. Lịch sử: FAIL theo thiết kế 2026-10-16 → 2026-10-20 (năm mã sai bị lưu không có currency = 048; `ABC` được lưu thành currency = 049). Đã gỡ marker `be_gap`.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_040
**Mô tả:** Currency quyết định mọi số tiền trên deal **có nghĩa là gì**, nên cho phép đổi về sau là âm thầm đổi mệnh giá một hợp đồng đã ký — đúng sự nhầm lẫn mà PR #148 đi dẹp. Vì thế `UpdateDealDto` **không có** field `currency`: một body chỉ chứa nó bị từ chối "No editable fields provided", và mã đã lưu phải **y nguyên** sau đó. Chứng minh giá trị **không dịch chuyển** quan trọng hơn mã trạng thái — một request có thể bị từ chối mà vẫn kịp ghi gì đó.
**Setup (tiền đề):** Partner active đã seed + một deal đăng ký theo currency của plan (vd `INR`).
**Các bước:**
1. Setup: một deal đăng ký theo currency của plan.
   → Kỳ vọng: deal được lưu với currency của plan; chọn một mã khác trong USD / VND / INR để thử PATCH.
2. Body chỉ có `currency` bị từ chối.
   → Kỳ vọng: `PATCH {currency: "<mã khác>"}` và dạng viết thường của nó đều trả 4xx (đo được: 400 "No editable fields provided"), không 2xx và không 5xx.
3. Currency đã lưu không đổi.
   → Kỳ vọng: đọc deal ra vẫn là currency của plan.
4. Currency không đi ké cùng một field được phép sửa.
   → Kỳ vọng: một PATCH mang field hợp lệ kèm `currency` vẫn để mã đã lưu là currency của plan — field không nhận diện bị loại bỏ, không được áp dụng.
**Teardown:** `created_resources` đánh dấu deal là lost; partner do fixture xoá.
**Kỳ vọng tổng:** Currency của deal không thể đổi sau khi đăng ký.
**Ghi chú:** PASSED (2026-10-20, plan INR, PATCH thử USD / usd → 400; PATCH trộn 200 và currency vẫn INR). Trước 2026-10-20 setup đăng ký deal hardcode USD bất kể plan; nay đăng ký trên catalog plan và **không gửi** `currency` trong payload, để plan quyết định (contract 2026-10-20 — xem _038). Chạy lại PASSED 2026-10-20 (run_20261020_162615). Bước 4 là thứ mã trạng thái một mình không phủ được: một lần từ chối mà vẫn ghi còn tệ hơn không từ chối.

### API · DEAL_APPROVAL_QUEUE

#### PARTNER_API_DEAL_APPROVAL_QUEUE_001
**Mô tả test:** SA từ chối một deal đang xếp hàng (registered) từ approval queue (POST /v1/sa/deals/{id}/reject, body reviewNotes).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; chọn một plan; đăng ký một deal (status 'registered' = xếp hàng chờ review).
**Các bước:**
1. Từ chối deal với một lý do (reviewNotes).
   → Expected: được chấp nhận (HTTP 201, envelope statusCode 200); status thành 'rejected'.
2. Verify việc từ chối bền vững (GET /v1/sa/deals/{id}).
   → Expected: deal fetch về status vẫn 'rejected'.
**Teardown:** xóa partner cha.
**Expected (tổng):** Một deal registered bị từ chối và giữ nguyên rejected.
**Ghi chú:** PASSED. Đối trọng negative/illegal-state là _011.

#### PARTNER_API_DEAL_APPROVAL_QUEUE_011
**Mô tả test:** Đối trọng negative của _001 (reject): ba target reject bất hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; đăng ký một deal và reject nó (status 'rejected') để case illegal-transition có target.
**Các bước:** (mỗi case = một POST /v1/sa/deals/{id}/reject)
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → **404** Not Found, message "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Deal đã rejected (illegal transition) → **400** 'cannot transition' (409 Conflict sẽ chính xác hơn, nhưng 400 được chấp nhận).
**Teardown:** xóa partner cha.
**Expected (tổng):** Id không tồn tại → 404; malformed id → 400; illegal transition → 400/409. Không bao giờ 5xx.
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap ghost-id (case 1): một id đúng định dạng nhưng không tồn tại giờ trả **404** "not found" (trước là 400). Cả 3 case đều pass. Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_DEAL_APPROVAL_QUEUE_012
**Mô tả:** Approval settings của SA (`/v1/sa/approval-settings`) — cấu hình approval chain mặc định toàn platform: đọc được, PUT sai thì bị từ chối và không đổi gì, PUT đúng thì được lưu, và partner tạo sau đó mang chain mặc định mới.
**Setup (tiền điều kiện):** Token SA; biết id SA user và id QA approver (ADMIN2) (không có → BLOCKED). Cấu hình là GLOBAL: chụp snapshot `GET /v1/sa/approval-settings`. Chỉ đổi rule partner; không bao giờ đặt `requiredApprovers` = 0.
**Các bước:**
1. GET cấu hình.
   → Mong đợi: partner / deal / commission đều có `requiredApprovers` trong 0..10 và số `defaultApprovers` bằng đúng số đó; `deal` có `conflictResolver` và `markWonApprover`.
2. PUT partner = {requiredApprovers 2, defaultApprovers [1 id]}.
   → Mong đợi: HTTP 400; rule partner không đổi.
3. PUT partner = {requiredApprovers 11, …}.
   → Mong đợi: HTTP 400; rule partner không đổi.
4. PUT partner = {requiredApprovers 1, defaultApprovers [SA user khác]}.
   → Mong đợi: 200/201; GET thấy approver mới; rule deal và commission không đổi; `updatedBy` = người gọi.
5. Tạo 1 partner (không approve — automation không ghim chain).
   → Mong đợi: approver trong `approvalChain` của nó = [default mới].
**Teardown:** PUT lại snapshot (finally); fixture `seeded_partner` xoá partner.
**Mong đợi (tổng thể):** cấu hình sai bị từ chối nguyên khối; thay đổi hợp lệ được lưu và áp dụng cho record mới.
**Ghi chú:** FAILED 26/11/2026 (run_20261126_124652, lặp lại ở run_20261126_145928) ở bước 5 — **BUG-API-069**: cài đặt lưu được (bước 1–4 pass), nhưng partner tạo ngay sau đó có `approvalChain: []` và `requiredApprovers: 0`. PASSED 16/11/2026 và 2026-11-06 (TC 2061112, run_20261106_221900).

### API · DEAL_COLLABORATION

#### PARTNER_API_DEAL_COLLABORATION_001
**Ghi chú (BLOCKED):** PRD §4.5 / §8.5 mô tả một **SHARED NOTES thread** trên mỗi deal — partner (trên stgpartners) và BlazeUp SA rep (trên stgsa) cùng thêm note vào CÙNG một deal, mỗi note ghi tác giả (actor) + timestamp, append-only (xem mock "SHARED NOTES" §4.5: "Jamie Walsh 1 May …" / "Sarah Chen 2 May …"). PRD §8.5 đặt write ở phía partner: `PATCH /v1/partner/deals/:id (notes, docs)`. CHƯA build trên staging: (a) deal partner-portal **chỉ GET** (`GET /v1/partner/portal/deals/{id}` — không PATCH) → partner không thêm note được; (b) phía SA (`PATCH /v1/sa/deals/{id}`) chỉ **đè 1 chuỗi `notes` phẳng** — không actor/timestamp từng note, không append, không thread chung. Tức tính năng shared-notes chưa tồn tại. KHÔNG re-scope thành "SA đè 1 chuỗi notes phẳng" rồi gọi là collaboration (đó là tính năng khác, nhỏ hơn, gọi vậy là sai bản chất). Unblock khi BE ship shared-notes thread (actor + timestamp, append, cả partner + SA viết).

#### PARTNER_API_DEAL_COLLABORATION_002
**Ghi chú (BLOCKED):** PRD §4.5 hiển thị mục **DOCUMENTS** trên mỗi deal ("[Upload]" + danh sách document) và §8.5 gộp vào `PATCH /v1/partner/deals/:id (notes, docs)`. CHƯA build trên staging: deal partner-portal chỉ GET, `UpdateDealDto` phía SA không có field `documents`, và PATCH kèm payload `documents` bị từ chối ("No editable fields provided") — không có endpoint để upload/list/download document của deal. Unblock khi BE expose surface deal-documents.

### API · PIPELINE_MANAGEMENT

#### PARTNER_API_PIPELINE_MANAGEMENT_001
**Mô tả test:** Một partner list các deal của mình (GET /partner/portal/deals) — chỉ trả về deal của CHÍNH nó (scoped).
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET danh sách deal của chính partner (GET /partner/portal/deals?limit=20).
   → Expected: HTTP 200; `data` là một list không rỗng.
2. Verify deal đã đăng ký xuất hiện VÀ list được scope theo caller.
   → Expected: id deal đã đăng ký có trong list VÀ mọi row có partnerId == partner của caller (không rò rỉ cross-partner).
**Teardown:** không có — deal vừa đăng ký ở lại partner dùng chung.
**Expected (tổng):** List deal của chính mình được scope đúng theo partner đã auth.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Đối trọng negative (filter/pagination không hợp lệ) là _011.

#### PARTNER_API_PIPELINE_MANAGEMENT_002
**Mô tả test:** Một partner lọc danh sách deal của mình theo status (GET /partner/portal/deals?status=registered).
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Lọc list deal của chính mình theo status=registered (GET /partner/portal/deals?limit=20&status=registered).
   → Expected: HTTP 200; không rỗng; mọi deal trả về có status 'registered' VÀ deal vừa đăng ký được bao gồm.
**Teardown:** không có — deal vừa đăng ký ở lại partner dùng chung.
**Expected (tổng):** Filter status được áp dụng đúng.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Enum deal-status hợp lệ: registered, approved, in_progress, won, lost, expired, rejected.

#### PARTNER_API_PIPELINE_MANAGEMENT_011
**Mô tả test:** Đối trọng negative của _001/_002: một filter không hợp lệ / pagination quá cỡ được BE validate và từ chối với 4xx + một message rõ ràng (không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:** (mỗi case = một GET /partner/portal/deals với một query không hợp lệ)
1. status=bogus (ngoài enum) → **400**, message đề cập "status".
2. limit=999999 (quá max) → **400**, message đề cập "limit".
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Expected (tổng):** Filter/pagination không hợp lệ bị từ chối (4xx), không bao giờ 5xx.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. BE validate cả hai (trả 400) — không lỏng.
#### PARTNER_API_PIPELINE_MANAGEMENT_012
**Mô tả:** SA đọc KPI pipeline trên toàn bộ partner (GET /sa-partners-api/v1/sa/deals/stats) — bản SA-wide của DASHBOARD_DATA_002, kèm khối provisioning watchdog chỉ thuộc về đây.
**Setup (tiền điều kiện):** Bước 1–3 không cần gì (chỉ đọc). Bước 4 đăng ký thêm một deal trên partner Referral cố định.
**Các bước:**
1. GET aggregate SA.
   → Mong đợi: HTTP 200; cùng scalar và bucket như bản portal, đều `int` và >= 0; total > 0 (staging có hơn một nghìn deal).
2. Kiểm `byProvisioningState`.
   → Mong đợi: CÓ ở đây, đủ bốn state (awaited|overdue|resolved|legacy_unknown), mỗi cái là int >= 0. Đây là surface duy nhất được phép lộ nó.
3. Đối chiếu với GET /v1/sa/deals.
   → Mong đợi: total của stats = total của list = sum(byStatus).
4. Partner Referral đăng ký một deal và đọc stats của chính mình.
   → Mong đợi: deal được tạo.
5. GET aggregate lọc theo partnerId đó, rồi theo một ghost partnerId.
   → Mong đợi: với partner thật, total = total của chính partner (và nhỏ hơn total toàn platform), byStatus[<status>] = bucket của chính nó; total = 0 với ghost.
**Teardown:** không có — deal vừa đăng ký ở lại partner dùng chung.
**Mong đợi (tổng thể):** aggregate SA là toàn hệ thống, có khối watchdog, khớp với list, và thu hẹp được theo partnerId.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Đo 2026-09-24: total 1412, byProvisioningState {awaited 0, overdue 81, resolved 0, legacy_unknown 0}. Bước 3 là assertion đáng giá nhất — hai view của cùng một collection mà lệch nhau nghĩa là match stage của stats đã trôi khỏi query của list, không có test nào khác bắt được. Bước 5 canh đúng failure mode của BUG-API-023: một con số SA nhận `partnerId` rồi bỏ qua sẽ báo số toàn hệ thống trên trang của một partner. LƯU Ý: feature row của endpoint này là §5.5 SA Analytics, nhưng TC của nó nằm ở section registry PIPELINE_MANAGEMENT — hai hệ phân loại khác nhau, cố ý.

#### PARTNER_API_PIPELINE_MANAGEMENT_013
**Mô tả:** Cặp negative của _012: mọi filter enum, id sai định dạng, và id đúng định dạng nhưng không khớp gì.
**Setup (tiền điều kiện):** Không có — chỉ đọc.
**Các bước:**
1. Filter status, dealType, conflictStatus và provisioningState, mỗi cái đặt 'bogus'.
   → Mong đợi: HTTP 400 mỗi lần, và mỗi body liệt kê đủ giá trị hợp lệ của filter đó.
2. Filter với partnerId='not-an-id'.
   → Mong đợi: HTTP 400.
3. Filter với ghost partnerId.
   → Mong đợi: HTTP 200, total = 0, và byStatus/byType/byProvisioningState vẫn còn đủ.
**Teardown:** không có.
**Mong đợi (tổng thể):** mọi filter không hợp lệ bị từ chối, và kết quả rỗng vẫn zero-filled đầy đủ.
**Ghi chú:** PASSED. Phần kiểm bucket ở bước 3 là cố ý: zero-filling phải sống sót qua một match rỗng, nếu không dashboard SA lọc theo một partner ít hoạt động sẽ hiện ô trống ở chỗ đáng lẽ là số 0.

### API · TENANT_PROVISIONING_ATTRIBUTION

> Ghi chú: các id TC của section này gom nhiều feature (close→provision→commission→attribution). Theo quyết định của user, giữ nguyên cách gom hiện tại; một số row thực sự thuộc về co-sell / commissions / CRM.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_001
**Ghi chú (BLOCKED):** Endpoint accept/lock split co-sell POST /v1/partner/deals/:id/cosell-split-accept không có trong dev build. (Gom nhầm — thực ra là một case co-sell.) Unblock khi BE ship nó.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_002
**Mô tả:** Chặng provision của chuỗi close→provision→commission (PRD v1.8 §7.1). Register, approve và WIN một deal referral, rồi assert win thật sự provision được tenant: `wonTenantId` + `goLiveAt` được stamp và `provisioningState='resolved'` trong một khoảng poll có giới hạn. `goLiveAt` là mốc bắt đầu cửa sổ eligibility của commission, nên đây là cổng mà mọi bước commission phía sau phụ thuộc.
**Setup (điều kiện trước):** 1 partner seed mới + 1 billing plan published; 1 deal referral đã register và approve (status 'approved'). Đường approve/win chạy được qua API (approve truyền plan `_id` catalog; win truyền `adminPhoneNumber` bắt buộc). **Win intake dùng data THẬT (2026-10-02):** admin của tenant là mailbox thật lấy từ `.env` (`PROVISION_ADMIN_EMAIL`/`_FIRST_NAME`/`_LAST_NAME`/`_PHONE`/`_COUNTRY`; COUNTRY là mã ISO 2 chữ, mặc định `VN`, dùng chung cho `country` của tenant, `countryCode` SĐT admin và country của prospect — BE validate `countryCode` theo alpha-2, không phải mã vùng), plus-address mỗi lần chạy (`you+prov-<id>@company.com`) — provisioning gửi login/xác nhận của tenant mới về đó; `tenantDomain` là label `qa-auto-prov-<id>` (không dấu chấm — đúng rule domain). SKIPPED (opt-in, không phải BLOCKED — để CI không đỏ) khi chưa set `PROVISION_ADMIN_EMAIL`.
**Test Steps:**
1. Mark deal (đã approved) thành won (win intake kèm `adminPhoneNumber{number,countryCode}` bắt buộc).
   → Expected: HTTP 201; status='won'; message xác nhận provisioning đã kick off.
2. Poll deal (≤90s, mỗi 10s) tới khi provisioning hoàn tất.
   → Expected: trong cửa sổ đó, `wonTenantId` và `goLiveAt` đều được set trên deal.
3. Deal WON có `wonTenantId` + `goLiveAt` được stamp.
   → Expected: `wonTenantId` khác rỗng (tenant đã provision) và `goLiveAt` có giá trị (mốc cửa sổ commission).
4. `provisioningState` đạt 'resolved'.
   → Expected: `provisioningState='resolved'` (không phải 'awaited'/'overdue') — deal không còn chờ provision.
**Teardown:** không, có chủ đích — dù PASS hay FAIL (thống nhất với BE 2026-10-02). Deal won được chuyển sang service provisioning của team khác xử lý bất đồng bộ; xoá partner giữa chừng sẽ cắt luồng đó và PO không còn gì để kiểm tra. Log in ra `KEPT for provisioning follow-up: partner=… deal=… tenantDomain=… adminEmail=…`. (Trước 2026-10-02 code xoá partner ở teardown, trái với dòng này.)
**Expected (tổng):** win một deal approved đẩy chuỗi provision async tới hoàn tất — tenant được provision và cửa sổ eligibility commission có thể bắt đầu.
**Ghi chú (FAIL — tái hiện BUG-API-033):** Phạm vi CHỈ chặng provision; chặng commission/accrual vẫn blocked ở _005/_006 (cần `COMMISSION_ACCRUAL_ENABLED=true` + event `payment.gateway.payment.succeeded`). Hiện FAIL chủ đích: trên staging không deal won nào đạt 'resolved' (byProvisioningState.resolved=0, overdue=117, won=262 tính tới 2026-10-01); `wonTenantId`/`goLiveAt` không bao giờ được stamp. §7.1 ghi BE=Done nhưng provisioning worker có vẻ không chạy trên staging — đã raise theo yêu cầu Khoa thành BUG-API-033. Sẽ chuyển PASS khi provisioning hoàn tất, trở thành regression guard cho §7.1.
**Ghi chú:** FAILED 2026-11-03 (TC 2061602) — **BUG-API-060** (Open, log 2026-11-04): deal giữ provisioningState='awaited' và không có goLiveAt khoảng 28 phút sau khi win (deal 6ae9c2af…: goLiveAt 11:17:17Z, provisioningResolvedAt 11:45:15Z), quá thời gian poll 90 giây.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_003
**Ghi chú (BLOCKED):** Phụ thuộc win/close + billing/invoice downstream ("reseller close → invoice nhắm reseller"). Unblock khi win + verify billing khả dụng.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_004
**Ghi chú (BLOCKED):** Phụ thuộc win/close + một tenant đã pre-provision + line-item billing downstream. Unblock khi expansion-close + verify billing được expose.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_005
**ĐÃ PHỦ (2026-11-17) bởi PARTNER_API_COMMISSIONS_PAYOUTS_025 bước 2 (commission accrued = rate đã chốt trên deal × số tiền; v1 không còn bậc NN/EN) — không viết TC riêng.**
**Ghi chú (SUPERSEDED bởi v1 — VIẾT LẠI):** Intent gốc "expansion NN → full rate" test **band** NN/EN/EE. **v1 SHIPPED đã BỎ band** (LLD `commission-recurring-accrual` §13): chỉ còn **1 flat rate deal-stamped** áp lên toàn bộ payment, gate bởi window nhị phân (`goLiveAt + COMMISSION_ELIGIBILITY_WINDOW_MONTHS`, mặc định 12mo, exclusive). Không có band NN để assert. → Re-scope thành: "commission accrued trên payment trong-window dùng `commissionRate` deal-stamped (flat, không phải band)". **Unblock:** commission giờ accrue từ `payment.gateway.payment.succeeded` (KHÔNG phải win) — cần `COMMISSION_ACCRUAL_ENABLED=true` + deal REFERRAL/CO-SELL đã WON có `goLiveAt` + cách bắn event payment-succeeded.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_006
**Mô tả:** Viết lại 2026-11-30 (v1 không còn band rate NN/EN/EE — LLD `commission-recurring-accrual` §13): mỗi lần thanh toán trong cửa sổ trên client Referral đã won sinh RIÊNG một dòng commission `ACCRUED` (chu kỳ billing → N dòng, §7.1), dòng nào cũng dùng MỘT rate cố định gắn trên deal lúc duyệt. Hai lần thanh toán khác invoice, khác số tiền → hai dòng, cùng rate, gross mỗi dòng = rate × số tiền của chính lần đó; dòng thứ nhất không bị lần thanh toán thứ hai làm thay đổi.
**Setup (điều kiện):** Một deal Referral đã WON SẴN của partner Referral cố định (fixture `won_referral_deal`: provisioning resolved, đã gắn rate, won ≥ 24 giờ, còn trong cửa sổ 12 tháng, là deal won duy nhất của tenant) — không có deal phù hợp hoặc thiếu `SA_INTERNAL_API_KEY` thì BLOCKED. Trigger thanh toán là `POST /v1/sa/admin/test-payment-event` (x-api-key nội bộ).
**Các bước:**
1. Giả lập thanh toán 1.200 USD (invoice 1) trên client đã won.
   → Kỳ vọng: 200.
2. Đọc commission của deal theo invoice 1.
   → Kỳ vọng: đúng 1 dòng, `status` accrued, `rate` = rate gắn trên deal, `basisCents` 1200, `grossAmountCents` = rate × 1200.
3. Giả lập thanh toán 800 USD (invoice 2, mới) trên cùng client.
   → Kỳ vọng: 200.
4. Đọc commission của deal theo invoice 2.
   → Kỳ vọng: đúng 1 dòng MỚI (`_id` khác dòng 1), `status` accrued, `rate` = rate của dòng 1, `basisCents` 800, `grossAmountCents` = rate × 800, cùng `dealId` / `partnerId` / `currency`; không có field password/token/secret.
5. Đọc lại dòng của invoice 1.
   → Kỳ vọng: vẫn 1 dòng, `_id` / `status` / `rate` / `basisCents` / `grossAmountCents` không đổi.
**Teardown:** không có — 2 dòng giữ ACCRUED trên deal dùng chung (giống dòng control của _025).
**Kỳ vọng tổng:** mỗi lần thanh toán trong cửa sổ sinh một commission riêng với cùng rate cố định của deal; không có band nào làm đổi rate.
**Ghi chú:** PASS 2026-11-30 (TC 2061606, run_20261130_132656; deal `6b07c8b1547ad32ea14c9879` → tenant 000461, rate 0,12: 1.200 → 144, 800 → 96). Các case negative (gửi lại cùng invoice, ngoài cửa sổ, tenant không có deal won) và idempotency của invoice lặp nằm ở COMMISSIONS_PAYOUTS_025 bước 3–4 — không lặp lại ở đây. Ý định gốc ("expansion EN → rate thấp hơn") test một band vòng đời mà v1 đã bỏ.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_007
**Ghi chú (BLOCKED):** Phụ thuộc flow deal-win (DEAL_018, deferred) + một CRM connector downstream để verify "deal won → CRM close won với tenant id". Unblock khi win chạy an toàn được.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_008
**Mô tả:** Tenant đã provision mang thông tin partner cố định: bản ghi tenant ghi tên partner, ledger attribution có client cùng deal đã thắng nó, và deal, tenant, attribution cùng một partner.
**Setup (điều kiện):** Deal WON mới nhất của partner Referral cố định có tenant đã provision (`provisioningState` resolved, có `wonTenantId`) — không có thì BLOCKED. Chỉ đọc.
**Các bước:**
1. GET /sa-tenants-api/tenants?search=<tenant id>.
   → Kỳ vọng: khối `partner` của tenant = `_id`, `name`, `code` của partner.
2. GET /v1/sa/partner-attributions?clientTenantId=<tenant id>.
   → Kỳ vọng: có dòng của deal thắng (`dealId`), có `source`, `billingModel`, `attachedAt`, `goLiveAt`, `status` và danh sách `attributionHistory`.
3. So deal, tenant và attribution.
   → Kỳ vọng: cùng `partnerId`; `goLiveAt` của attribution = của deal.
**Teardown:** không có — chỉ đọc.
**Kỳ vọng tổng:** khi tenant được provision, partner được ghi vào tenant và attribution của nó.
**Ghi chú:** PASS 2026-11-17 (TC 2061608; tenant của deal 6afaa05b…, Nhaccuatui PAR-324459, source partner_referral, billing direct). Trước đây BLOCKED vì staging chưa provision được tenant từ deal won (provisioning chạy từ 2026-10-20; mỗi lần win mất ~20–70 phút, BUG-API-060).

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_009
**Ghi chú (BLOCKED):** Không có API expose cho một SA override tenant-attribution với two-eye (dual) approval + history. Unblock khi BE expose endpoint attribution-override.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_010
**Ghi chú (BLOCKED):** Endpoint lock-after-accept split co-sell POST /v1/partner/deals/:id/cosell-split-accept không có trong dev build. Cùng endpoint với _001. Unblock khi BE ship nó.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_011
**ĐÃ PHỦ (2026-11-17) bởi PARTNER_API_DEAL_REGISTRATION_PIPELINE_021 (ca expectedCloseDate sai) — không viết TC riêng.**
**Ghi chú (NOT_STARTED — redundant / cross-ref):** "Validate expectedCloseDate không hợp lệ → 400" đã được kiểm bởi **DEAL_REGISTRATION_PIPELINE_021** (case bad-date: `expectedCloseDate` không đúng ISO-8601 → 400, và thiếu expectedCloseDate → 400). _021 hiện PASS nên validation này đã được cover. KHÔNG blocked — chỉ là không có assertion riêng nào để thêm nếu build standalone. KHÔNG build trùng; coi như đã cover bởi _021. (Nếu sau này cần dòng standalone thì trỏ vào cùng validation ngày của POST /v1/sa/deals.)

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_012
**Mô tả:** SA đọc sổ attribution tenant↔partner (GET /sa-partners-api/v1/sa/partner-attributions) và một dòng theo id. Assert envelope, schema dòng, rằng filter `partnerId` và `status` thực sự thu hẹp kết quả, rằng route chi tiết trả đúng dòng được hỏi, và — bước chịu lực — rằng view SA trải trên NHIỀU HƠN MỘT partner, tức ngược hẳn với route portal.
**Setup (tiền điều kiện):** Sổ có ít nhất một dòng. Automation không tạo được attribution (chỉ được ghi khi tenant của deal đã win được provision), nên các dòng là đọc chứ không seed; mọi id đều tìm lúc runtime và không ghi gì cả.
**Các bước:**
1. GET sổ với limit=50.
   → Mong đợi: HTTP 200; envelope {statusCode, data[], total, message}; có ít nhất một dòng — sổ rỗng thì fail tiền điều kiện rõ ràng chứ không pass trên tập rỗng.
2. Kiểm mọi dòng.
   → Mong đợi: mỗi dòng có _id/partnerId/partnerName/clientTenantId/status/clientLifecycleState/source/arrCents/currency/attachedAt; `status` thuộc (active|terminated); `clientLifecycleState` thuộc (active|suspended|churned); `arrCents` là int; không có key password/token/secret/credential.
3. Đếm số `partnerId` khác nhau trên trang.
   → Mong đợi: nhiều hơn một — sổ SA không được bị chặn phạm vi theo partner; việc chặn đó thuộc về route portal.
4. Filter theo `partnerId` của dòng đầu.
   → Mong đợi: kết quả không rỗng, mọi dòng đều mang partnerId đó, và `total` nhỏ hơn lúc không filter.
5. Filter theo `status` của dòng đó.
   → Mong đợi: chỉ có dòng mang status đó.
6. GET /partner-attributions/{id} của dòng đầu.
   → Mong đợi: CÙNG _id và partnerId với dòng trong list — không phải một dòng bất kỳ.
**Teardown:** không có — chỉ đọc.
**Mong đợi (tổng thể):** sổ SA là SA-wide, filter thu hẹp thật chứ không phải nhận rồi bỏ qua, và route chi tiết trả chính xác.
**Ghi chú:** PASSED. Đo 2026-09-23: total=10 trên **6 partner khác nhau**; filter partnerId thu hẹp 10 → 1; route chi tiết trả đúng dòng được hỏi. Bước 3 là bước chịu lực và ghép cặp với CLIENT_HEALTH_MSP_010 bước 4 — hai bên chốt đủ hai nửa của ranh giới phạm vi: bên này SA đọc được dòng của mọi partner, bên kia partner đọc dòng của người khác thì nhận đúng "not found" như id không tồn tại. Bước 4 viết để bắt đúng failure mode của BUG-API-023 (filter nhận rồi bỏ qua); ở đây không xảy ra.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_013
**Mô tả:** Cặp negative của _012: giá trị ngoài enum, id sai định dạng ở cả filter lẫn path, id đúng định dạng nhưng không khớp gì, và phân trang vô nghĩa.
**Setup (tiền điều kiện):** Không có — chỉ đọc.
**Các bước:**
1. Filter status='bogus', rồi clientLifecycleState='bogus'.
   → Mong đợi: HTTP 400 cả hai, mỗi body liệt kê đủ giá trị hợp lệ.
2. Filter partnerId='not-an-id'; GET /partner-attributions/not-an-id.
   → Mong đợi: HTTP 400 cả hai.
3. Filter bằng ghost partnerId; GET /partner-attributions/{ghost id}.
   → Mong đợi: filter trả 200 với total = 0 (không khớp không phải lỗi); route chi tiết từ chối bằng 4xx, không bao giờ 200 và không bao giờ 5xx.
4. GET sổ với limit=-1, limit=0, page='abc'.
   → Mong đợi: HTTP 400 cả ba.
**Teardown:** không có — chỉ đọc.
**Mong đợi (tổng thể):** mọi filter và id không hợp lệ đều bị từ chối, và kết quả rỗng được phân biệt với lỗi.
**Ghi chú (FAILED — chủ đích, BUG-API-028):** Bước 1–3 pass hết. Bước 4 fail — `limit=-1` bị từ chối đúng với 400 ("Invalid pagination: limit must be a positive integer"), nhưng `limit=0` và `page='abc'` đều trả 200 kèm **toàn bộ 10 dòng**. Khác với route portal, list này KHÔNG rỗng, nên caller thật sự nhận được cả sổ SA-wide trong một trang. Đây là endpoint **thứ tư** cùng root cause sau BUG-API-025 (/v1/sa/deals), BUG-API-026 (/portal/modules) và BUG-API-027 (/portal/clients) — cả bốn đều từ chối `limit=-1` và chấp nhận `limit=0`/`page=abc`, cho thấy đây là **một** validator phân trang dùng chung chứ không phải bốn chỗ sót riêng lẻ. Đề nghị sửa một lần ở tầng đó, đóng cả bốn. Cần BE xác nhận.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_014
**Mô tả:** Chuyển 1 attribution ACTIVE (1 client tenant) sang partner khác (`POST /v1/sa/partner-attributions/{id}/transfer`): vi phạm two-eye, lý do quá ngắn và chuyển về chính partner hiện tại đều bị từ chối và không đổi gì; chuyển hợp lệ thì client đổi partner, có lịch sử và client relationships được đồng bộ lại.
**Setup (tiền điều kiện):** Token SA; biết id SA user và id QA approver (không có → BLOCKED). 2 partner tạm ACTIVE A và B. 1 tenant ACTIVE trên staging chưa có attribution (tìm động, không hard-code — không có → BLOCKED) gắn vào A qua `assign-tenant` (referral), nên không đụng attribution có sẵn.
**Các bước:**
1. Chuyển sang B với `approvedBy` = chính người gọi.
   → Mong đợi: 4xx; vẫn là partner A.
2. Chuyển sang B với lý do 9 ký tự.
   → Mong đợi: 400; vẫn là partner A.
3. Chuyển sang A (partner hiện tại).
   → Mong đợi: 400.
4. Chuyển hợp lệ sang B (lý do ≥ 10 ký tự, `approvedBy` = QA approver).
   → Mong đợi: 200/201; `partnerId` = B; status active; `dealId` bị bỏ; `attributionHistory` kết thúc bằng B, sau A.
5. Lấy client relationships của tenant (`GET /v1/sa/partner-client-relationships?clientTenantId=…`).
   → Mong đợi: relationship của A `ended` với `endReason = attribution_transferred`; của B `active`.
**Teardown:** terminate attribution (khi partner còn ACTIVE); xoá 2 partner.
**Mong đợi (tổng thể):** chuyển attribution cần người thứ 2 duyệt, lý do thật và partner khác; hợp lệ thì client và relationships đi theo.
**Ghi chú:** FAILED 2026-11-06 (TC 2061614, run_20261106_213825): bước 1–4 pass (403 / 400 / 400 / 201 có history). Bước 5: tenant không có dòng relationship nào (A và B đều `None`). Cùng nguyên nhân với _015: `partner-client-relationships` rỗng trên staging với mọi partner và tenant đã probe. Thuộc BUG-API-067 (log trên _015, `ALSO FAILS: TC-2061614`); nguyên nhân cần BE xác nhận (writer / backfill relationship đã deploy lên staging chưa?).

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_015
**Mô tả:** Liệt kê client relationships (`GET /v1/sa/partner-client-relationships`) theo partner / theo client tenant; không có filter nào, trang > 100 hoặc id sai định dạng thì bị từ chối; ghost partner trả rỗng.
**Setup (tiền điều kiện):** Partner Referral cố định (`test_members.referral.partner_id`, không có → BLOCKED) và 1 client ACTIVE của nó lấy từ sổ attribution. Chỉ đọc.
**Các bước:**
1. Theo `partnerId`.
   → Mong đợi: ≥ 1 dòng (partner có client active); mọi dòng thuộc partner đó; `relationshipType` thuộc reseller_of_record / implementation / referral; `status` thuộc pending / active / ended.
2. Theo `clientTenantId` (client active ở trên).
   → Mong đợi: partner nằm trong danh sách relationships của tenant.
3. Không có filter nào.
   → Mong đợi: 400 `relationship_filter_required`.
4. `limit=101`; `partnerId=not-an-id`; ghost partnerId.
   → Mong đợi: 400; 400; 200 với 0 dòng.
**Teardown:** không có — chỉ đọc.
**Mong đợi (tổng thể):** relationships của client đã attribution được liệt kê và filter được validate.
**Ghi chú:** FAILED 2026-11-06 (TC 2061615, run_20261106_221359): bước 3–4 pass; bước 1–2 không có dòng nào (partner 6adecfba… có attribution active, client 000401 trả `[]`). Rỗng với mọi partner / tenant đã probe, kể cả tenant vừa được _014 gắn. Đã log BUG-API-067 (2026-11-06); nguyên nhân cần BE xác nhận (writer / backfill relationship đã deploy lên staging chưa?).

### API · REFERRAL_ATTRIBUTION

#### PARTNER_API_REFERRAL_ATTRIBUTION_001
**Ghi chú (BLOCKED):** Endpoint referral-attribution (GET/POST /v1/partner/referral-links) vắng khỏi spec đã deploy (xác nhận 2026-06-30: 0 referral path); TTL Redis 30 ngày cũng cần điều khiển đồng hồ. Unblock khi BE ship API referral-links + một test clock.

#### PARTNER_API_REFERRAL_ATTRIBUTION_002
**Ghi chú (BLOCKED):** [API pending 2026-05-27] GET/POST /v1/partner/referral-links — endpoint referral attribution chưa có trong dev build

#### PARTNER_API_REFERRAL_ATTRIBUTION_003
**Ghi chú (BLOCKED):** [API pending 2026-05-27] GET/POST /v1/partner/referral-links — endpoint referral attribution chưa có trong dev build

#### PARTNER_API_REFERRAL_ATTRIBUTION_004
**Ghi chú (BLOCKED):** [API pending 2026-05-27] GET/POST /v1/partner/referral-links — endpoint referral attribution chưa có trong dev build

### API · CLIENT_HEALTH_MSP

> Đã ship một phần. Ghi chú 2026-06-30 đánh dấu cả module BLOCKED theo path `/v1/partner/clients/*`; thực tế nó ship dưới **`/v1/partner/portal/clients`**. Probe lại 2026-09-21: path cũ trả 404, path portal trả 200.
>
> **Đo lại 2026-10-15 (theo tài liệu BE "Partner Auth Hardening + My Clients and Dashboard APIs" §2, v26 / PR #147) — hai câu ở trên nay đã LỖI THỜI:**
> * Có **ba** route chứ không phải hai: `GET /clients`, `GET /clients/{clientTenantId}` và `GET /clients/{clientTenantId}/commissions`. Card khoá theo **clientTenantId** (vd `000363`), **không** phải attribution `_id` — truyền attribution id sẽ nhận 404. `health` và `tickets` không còn vắng mặt; chúng **bật mặc định** từ PR #147. _002.._009 vẫn BLOCKED nhưng vì lý do riêng của chúng (consent, provisioning, handoff, MSP tier), không phải vì thiếu card.
> * Câu "automation không chạm tới được một dòng" không còn đúng. **`POST /v1/sa/deals/assign-tenant`** gắn một tenant **có sẵn** và tạo thẳng won deal + attribution, nên đường positive chạy được mà **không cần** `/win` (đang không gọi được vì BUG-API-043) và không cần worker provisioning. _011.._017 dùng cách này.
>
> Cách setup đó **ghi vào dữ liệu dùng chung của staging** — nó gắn một tenant thật — nên _011.._017 **dùng chung MỘT client** qua fixture module-scope `attributed_client`: mỗi lần chạy chỉ gắn 1 lần thay vì 5. Fixture thả tenant ra bằng `terminate_attribution` **trước** khi xoá partner. **Thứ tự này không thể đảo:** xoá partner trước thì partner thành `suspended`, mọi mutation attribution bị đóng băng (`409 "… frozen until it is reactivated"`) mà **không có route kích hoạt lại** — attribution kẹt vĩnh viễn.
>
> Các known gap mà tài liệu BE §3.1 ghi rõ, và các TC này **assert đúng như vậy** thay vì chống lại: `clientTenantName` không bao giờ được trả (nên **search theo tên luôn ra rỗng**), `clientLifecycleState` luôn `active`, `currency` luôn `USD`, và dòng commission còn rỗng cho tới khi bật accrual (review finding G5-1).

#### PARTNER_API_CLIENT_HEALTH_MSP_001
**Mô tả:** Partner đọc danh sách tenant post-close của chính mình (GET /sa-partners-api/v1/partner/portal/clients). Chứng minh envelope, rằng list rỗng là câu trả lời đúng chứ không phải lỗi, và rằng phạm vi đọc lấy từ JWT chứ không từ query parameter. Route chi tiết thuộc về _010 — partner không tự tạo được attribution nên không có id nào của chính mình để fetch, route đó không có positive case nào automation chạm tới được.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. Session của partner Channel (`PARTNER_CHANNEL_*`) là partner còn lại. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET My Clients (partner Referral) và danh sách của partner Channel.
   → Mong đợi: HTTP 200; envelope {statusCode, data[], total, message}; total ≥ số dòng; `message` không rỗng; hai danh sách không có client tenant nào chung.
2. Kiểm mọi dòng trả về theo đúng portal mapper.
   → Mong đợi: mỗi dòng có id/clientTenantId/clientTenantName/arrCents/currency/clientLifecycleState/billingModel/source/attachedAt, và KHÔNG có attributionHistory/commissionStructure/suspensionTrigger/partnerId, cũng không có key password/token/secret/credential.
3. GET lại kèm `partnerId` = id của partner Channel trong query.
   → Mong đợi: `total` không đổi — phạm vi lấy từ JWT, không bao giờ từ query string.
4. GET với limit=5, page=1.
   → Mong đợi: tối đa 5 dòng và `total` không đổi — `total` đếm cả tập kết quả, không phải một trang.
**Teardown:** không có — chỉ đọc.
**Mong đợi (tổng thể):** read My Clients bị chặn phạm vi theo JWT, an toàn cho portal, và coi kết quả rỗng là 200 hợp lệ.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Bước 2 cố ý viết để chạy trên bất kỳ dòng nào có, thay vì skip: khi provisioning chạy được, đây chính là chỗ chứng minh response là dòng portal đã map chứ không phải document attribution thô. Bước 3 là bước chịu lực — comment BE ghi rõ `partnerId` "never comes from the query string", và bước này assert đúng điều đó.

#### PARTNER_API_CLIENT_HEALTH_MSP_010
**Mô tả:** Cặp negative của _001, và là nơi phủ route chi tiết (GET /portal/clients/{id}): attribution id không tồn tại, id sai định dạng, một id THẬT thuộc partner khác, và phân trang vô nghĩa. Route này không có positive case chạm tới được — partner không tự tạo được attribution — nên mọi case của nó đều là từ chối.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET /portal/clients/{ghost id} với id đúng định dạng nhưng không thể tồn tại.
   → Mong đợi: 4xx nêu rõ không tìm thấy cái gì — không bao giờ 200 kèm record, không bao giờ 5xx.
2. GET /portal/clients/not-an-id.
   → Mong đợi: HTTP 400.
3. Kiểm body của cả hai lần từ chối.
   → Mong đợi: không lần nào chứa field của client row.
4. Tìm một attribution thuộc partner KHÁC từ list SA-wide, rồi GET nó bằng portal session của partner này.
   → Mong đợi: không bao giờ 200; status code PHẢI giống hệt ghost id ở bước 1, và body không có field row — nếu khác nhau thì caller biết được id nào tồn tại và có thể dò id của partner khác.
5. GET /portal/clients với limit=-1, limit=0, page='abc'.
   → Mong đợi: HTTP 400 cả ba.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Mong đợi (tổng thể):** mọi input không hợp lệ, thuộc partner khác, hoặc vô nghĩa đều bị từ chối, và không lần từ chối nào tiết lộ record có tồn tại hay không.
**Ghi chú (FAILED — chủ đích, BUG-API-027):** FAIL (BUG-API-042 — unchanged) 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: Bước 1–4 pass. Bước 4 là bước chịu lực và giờ đã **chứng minh được** chứ không còn là giả định: attribution `6a72acaea5cf85c2f783548a` (partner `6a71c288a5cf85c2f7834bf8`) trả đúng cùng một 400 "not found" như ghost id — không có existence oracle. Foreign id được tìm lúc runtime từ `GET /v1/sa/partner-attributions`, không hard-code, và không ghi gì vào nó; nếu staging không còn attribution nào thì bước này tự báo UNPROVEN thay vì pass im lặng. Bước 5 fail — `limit=-1` bị từ chối đúng với 400, nhưng `limit=0` và `page='abc'` đều trả 200. Đây là endpoint thứ ba cùng root cause sau BUG-API-025 (/v1/sa/deals) và BUG-API-026 (/portal/modules) — nên sửa một lần dùng chung, không phải ba lần. Cần BE xác nhận.

#### PARTNER_API_CLIENT_HEALTH_MSP_002
**Ghi chú (BLOCKED):** GET /v1/partner/clients/:tenantId/health (metric usage/renewal/ticket) chưa implement.

#### PARTNER_API_CLIENT_HEALTH_MSP_003
**Ghi chú (BLOCKED):** GET /v1/partner/clients/:tenantId/tickets (không có MSP consent → chỉ count + severity) chưa implement. Cặp với _004.

#### PARTNER_API_CLIENT_HEALTH_MSP_004
**Ghi chú (BLOCKED):** GET /v1/partner/clients/:tenantId/tickets (có MSP consent → full nội dung ticket) chưa implement. Cặp với _003.

#### PARTNER_API_CLIENT_HEALTH_MSP_005
**Ghi chú (BLOCKED):** PATCH MSP consent dưới /v1/partner/clients/* (revoke → dừng truy cập nội dung ngay lập tức) chưa implement.

#### PARTNER_API_CLIENT_HEALTH_MSP_006
**Ghi chú (BLOCKED):** POST MSP tenant provision dưới /v1/partner/clients/* (tạo một tenant partner_managed) chưa implement.

#### PARTNER_API_CLIENT_HEALTH_MSP_007
**Ghi chú (BLOCKED):** MSP handoff/transfer dưới /v1/partner/clients/* (giữ history cũ + phát event) chưa implement.

#### PARTNER_API_CLIENT_HEALTH_MSP_008
**Ghi chú (BLOCKED):** MSP tier qualification (tổng ARR quản lý) dưới /v1/partner/clients/* chưa implement; cũng là một calc downstream.

#### PARTNER_API_CLIENT_HEALTH_MSP_009
**Ghi chú (BLOCKED):** Audit grant/revoke MSP consent dưới /v1/partner/clients/* (event với actor + timestamp, đổi truy cập ngay lập tức) chưa implement.

#### PARTNER_API_CLIENT_HEALTH_MSP_011
**Mô tả:** Client card gồm bảy section **độc lập** (`header`, `health`, `tickets`, `narrative`, `renewal`, `commissions`, `commissionTerms`), mỗi section là `{available: true, data}` hoặc `{available: false, reason}`. Màn hình partner render từng section riêng, nên một section hỏng **không được** kéo sập cả card. Kiểm hết các section và gom lỗi, để một section hỏng không che các section còn lại.
**Setup (tiền đề):** `attributed_client` dùng chung (fixture cấp module): một tenant staging có sẵn được gắn vào partner Referral CỐ ĐỊNH qua `POST /v1/sa/deals/assign-tenant` (gỡ attribution khi dọn dẹp, không xoá partner), đọc qua phiên portal của admin Referral.
**Các bước:**
1. Card trả lời theo CLIENT TENANT id.
   → Kỳ vọng: HTTP 200 và `data.clientTenantId` đúng bằng id đã hỏi (nếu truyền attribution id sẽ là 404).
2. Đủ bảy section và đúng hình dạng.
   → Kỳ vọng: có đủ bảy section; mỗi section có `available` kiểu bool; available ⇒ có khoá `data`; không available ⇒ có `reason` thuộc NOT_ENABLED / UNAVAILABLE / CLIENT_INACTIVE / NO_DATA.
3. Section không available không làm hỏng card.
   → Kỳ vọng: section available và không available cùng tồn tại trong một response 200; nếu **mọi** section đều không available thì tính độc lập chưa được chứng minh và phải báo ra.
4. `header` khớp với dòng trong list của cùng client.
   → Kỳ vọng: `id`, `clientTenantId`, `arrCents`, `currency`, `billingModel`, `source` giống hệt nhau giữa card và `GET /clients`; `clientTenantName` vắng mặt được chấp nhận vì đó là gap đã biết.
5. Card không lộ field nội bộ hay nhạy cảm.
   → Kỳ vọng: không có `attributionHistory`, `commissionStructure`, `suspensionTrigger`, `partnerId`, và không có password/token/secret/credential ở bất kỳ đâu trong body.
**Teardown:** fixture terminate attribution (two-eye, `approvedBy` = QA approver), trả tenant lại cho lần chạy sau; partner cố định không bao giờ bị xoá.
**Kỳ vọng tổng:** Card render bảy section độc lập, đúng hình dạng, và không lộ gì nội bộ.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_132149) trên partner Referral cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-15, run_20261015_152223). Đo trên một lần attach mới: `header` available, `health` NO_DATA, `tickets` available với số đếm 0, `narrative`/`renewal` NOT_ENABLED, `commissions` available và rỗng, `commissionTerms` NOT_ENABLED.

#### PARTNER_API_CLIENT_HEALTH_MSP_012
**Mô tả:** `health` lấy từ tenant service nên **cả hai** kết quả đều đúng: có dữ liệu, hoặc section không available kèm lý do. Thứ không được phép là dạng thứ ba — available mà sai hình dạng, hoặc không available với `reason` ngoài tập đã định nghĩa.
**Setup (tiền đề):** `attributed_client` dùng chung (fixture cấp module): một tenant staging có sẵn được gắn vào partner Referral CỐ ĐỊNH qua `POST /v1/sa/deals/assign-tenant` (gỡ attribution khi dọn dẹp, không xoá partner), đọc qua phiên portal của admin Referral.
**Các bước:**
1. Đọc card và lấy `health`.
   → Kỳ vọng: section tồn tại và có `available` kiểu bool.
2. Không available thì phải nêu đúng lý do đã định nghĩa.
   → Kỳ vọng: khi không available, `reason` ∈ NOT_ENABLED / UNAVAILABLE / CLIENT_INACTIVE / NO_DATA.
3. Khi available thì đúng hình dạng tài liệu.
   → Kỳ vọng: có `asOf`, `window`, `users`, `modules`, `score`, `status`, `subScores`; `status` ∈ HEALTHY / AT_RISK / CRITICAL; `users.activePercent` là số hoặc **null**, và phải null (không phải 0) khi không có licensed user để UI hiện "n/a".
**Teardown:** Fixture dùng chung (xem _011).
**Kỳ vọng tổng:** Section health luôn là dữ liệu đúng dạng hoặc một lý do đã khai báo — không có dạng thứ ba.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_132149) trên partner Referral cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-15). Quan sát được `NO_DATA`, đây là trường hợp phổ biến: tenant service chưa có bản ghi sử dụng cho client vừa gắn.

#### PARTNER_API_CLIENT_HEALTH_MSP_013
**Mô tả:** Section còn lại lấy từ tenant service. Ngoài hình dạng, có một tính chất đáng bắt BE giữ: tổng số đếm theo từng mức severity phải bằng `openTotal`, nếu không thì tile hiện một tổng mâu thuẫn với chính phần chi tiết của nó.
**Setup (tiền đề):** `attributed_client` dùng chung (fixture cấp module): một tenant staging có sẵn được gắn vào partner Referral CỐ ĐỊNH qua `POST /v1/sa/deals/assign-tenant` (gỡ attribution khi dọn dẹp, không xoá partner), đọc qua phiên portal của admin Referral.
**Các bước:**
1. Đọc card và lấy `tickets`.
   → Kỳ vọng: section tồn tại và có `available` kiểu bool.
2. Khi available phải có asOf + đủ các mức severity.
   → Kỳ vọng: có `asOf`, `openTotal` kiểu int, và `openBySeverity` đủ P1, P2, P3, P4, UNSPECIFIED.
3. Phần chi tiết cộng lại bằng openTotal.
   → Kỳ vọng: tổng các giá trị int trong `openBySeverity` đúng bằng `openTotal`.
**Teardown:** Fixture dùng chung (xem _011).
**Kỳ vọng tổng:** Section tickets đúng hình dạng và số đếm khớp với tổng của chính nó.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_132149) trên partner Referral cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-15). Quan sát `available` với `openTotal=0` và mọi severity bằng 0 — số đếm khớp.

#### PARTNER_API_CLIENT_HEALTH_MSP_014
**Mô tả:** Partner được xem **điều khoản** sẽ áp dụng (rate, phiên bản bảng rate, cờ accrual, ngày hết hiệu lực) nhưng **không bao giờ** được xem một con số tiền — một khoản tiền ở đây là commission bị lộ ra ngoài section commissions. `data: null` là câu trả lời *available* hợp lệ ("không có điều khoản định kỳ nào áp dụng") và không được nhầm với section không available.
**Setup (tiền đề):** `attributed_client` dùng chung (fixture cấp module): một tenant staging có sẵn được gắn vào partner Referral CỐ ĐỊNH qua `POST /v1/sa/deals/assign-tenant` (gỡ attribution khi dọn dẹp, không xoá partner), đọc qua phiên portal của admin Referral.
**Các bước:**
1. Đọc card và lấy `commissionTerms`.
   → Kỳ vọng: section tồn tại và có `available` kiểu bool.
2. `available` với data null là hợp lệ.
   → Kỳ vọng: `available: true` kèm `data: null` là PASS; nếu có data thì `rate` là số và là phân số trong [0, 1] (0.2 = 20%).
3. Không lộ bất kỳ khoản tiền nào ở đây.
   → Kỳ vọng: không có field nào tên chứa `cents` hoặc `amount`.
**Teardown:** Fixture dùng chung (xem _011).
**Kỳ vọng tổng:** commissionTerms hiện điều khoản, không hiện tiền.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_132149) trên partner Referral cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-15). Quan sát `NOT_ENABLED` với lần attach kiểu referral không kèm `commissionStructure`. Tài liệu BE §2.2 vẽ section này ở trạng thái *available* kèm rate, nên nhánh available sẽ được chạy ngay khi một lần attach có mang điều khoản commission.

#### PARTNER_API_CLIENT_HEALTH_MSP_015
**Mô tả:** Card chỉ mang trang đầu của commission; `GET /clients/{clientTenantId}/commissions` là nút "load more" phía sau. Danh sách rỗng hiện là câu trả lời đúng (accrual từ billing chưa bật — review finding G5-1), nên TC này giữ **hợp đồng** chứ không giữ số dòng: envelope hợp lệ, phân trang được validate, và `total` khớp với section commissions của chính card.
**Setup (tiền đề):** `attributed_client` dùng chung (fixture cấp module): một tenant staging có sẵn được gắn vào partner Referral CỐ ĐỊNH qua `POST /v1/sa/deals/assign-tenant` (gỡ attribution khi dọn dẹp, không xoá partner), đọc qua phiên portal của admin Referral.
**Các bước:**
1. Route history trả về envelope dạng list.
   → Kỳ vọng: HTTP 200 với `data` là list và `total` kiểu int.
2. Nếu có dòng thì phải đủ field tài liệu.
   → Kỳ vọng: mỗi dòng có `id`, `commissionType`, `status`, `netAmountCents`, `currency`; dòng `paid` phải có `paidAt`. Danh sách rỗng là đúng và được ghi nhận chứ không fail.
3. `total` khớp với section commissions của card.
   → Kỳ vọng: `commissions.data.total` trên card bằng `total` của route này — cùng một client thì số commission không được khác nhau giữa hai route.
4. Phân trang được validate chứ không bị bỏ qua.
   → Kỳ vọng: `limit=0`, `limit=101` và `skip=-1` đều bị từ chối 400 (khoảng hợp lệ 1–100), không trả 200 và không 5xx.
**Teardown:** Fixture dùng chung (xem _011).
**Kỳ vọng tổng:** Envelope, luật phân trang và total của lịch sử commission vẫn đúng ngay cả khi danh sách rỗng hợp lệ.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_132149) trên partner Referral cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-15). `data: []`, `total: 0`, khớp với card; cả ba giá trị phân trang sai đều bị từ chối.

#### PARTNER_API_CLIENT_HEALTH_MSP_016
**Mô tả:** Negative. BE cố ý chỉ ship một giá trị filter: `renewal_this_quarter` và `at_risk` bị từ chối 400 **vì** dữ liệu phía sau chúng chưa tồn tại. Một filter bị âm thầm bỏ qua còn tệ hơn bị từ chối — partner sẽ đọc một danh sách chưa lọc mà tưởng đã lọc. Chạy hết các case và gom lỗi.
**Setup (tiền đề):** Phiên portal của admin Referral cố định (không cần client dùng chung — đây là rule ở mức danh sách).
**Các bước:**
1. `filter=all` được chấp nhận.
   → Kỳ vọng: HTTP 200 với envelope list hợp lệ.
2. Các filter chưa làm thì bị từ chối, không bị bỏ qua.
   → Kỳ vọng: `filter=renewal_this_quarter` và `filter=at_risk` đều trả 400.
3. Giá trị ngoài enum bị từ chối y hệt.
   → Kỳ vọng: `filter=bogus` trả 400 — enum trong OpenAPI chỉ có `all`.
**Teardown:** Fixture dùng chung (xem _011).
**Kỳ vọng tổng:** Chỉ giá trị filter đã tài liệu hoá được chấp nhận; còn lại bị từ chối chứ không bị bỏ qua.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_132149) trên partner Referral cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-15). Thay thế `PARTNER_UI_MY_CLIENTS_007` / `_008` trong plan — hai TC đó viết với kỳ vọng hai filter này **chạy được**, trong khi theo tài liệu BE chúng bị từ chối có chủ đích.

#### PARTNER_API_CLIENT_HEALTH_MSP_017
**Mô tả:** Negative, và là tính chất bảo mật chịu lực của feature này. Client không phải của mình, client chưa từng tồn tại, và chuỗi không phải id — cả ba phải bị từ chối **giống hệt nhau**. Nếu khác nhau, partner có thể suy ra tenant id nào là khách hàng BlazeUp bằng cách đọc sự khác biệt đó. Việc client **của chính partner** trả 200 là bằng chứng rằng các lần từ chối kia là quyết định thật, chứ không phải route lúc nào cũng 404. Id client của partner khác được **tìm tại runtime** từ danh sách attribution phía SA, không hard-code, và không ghi gì vào đó.
**Setup (tiền đề):** `attributed_client` dùng chung (fixture cấp module): một tenant staging có sẵn được gắn vào partner Referral CỐ ĐỊNH qua `POST /v1/sa/deals/assign-tenant` (gỡ attribution khi dọn dẹp, không xoá partner), đọc qua phiên portal của admin Referral.
**Các bước:**
1. Client của chính partner trả 200.
   → Kỳ vọng: HTTP 200 — route không phải cái gì cũng 404.
2. Ghost id và id sai định dạng đều bị từ chối.
   → Kỳ vọng: `000000000000000000000000` và `not-an-id` đều trả 4xx, không 200 và không 5xx.
3. Client **thật** của partner khác cũng bị từ chối.
   → Kỳ vọng: một `clientTenantId` tìm được từ attribution của partner khác bị từ chối, không trả 200. Nếu staging không có attribution nào của partner khác thì bước này tự báo UNPROVEN chứ không lặng lẽ pass.
4. Các lần từ chối không phân biệt được với nhau.
   → Kỳ vọng: ghost, sai định dạng và của-người-khác đều trả **cùng một** status, và không cái nào vọng lại field của client row.
**Teardown:** Fixture dùng chung (xem _011).
**Kỳ vọng tổng:** Mọi id không phải client của partner này đều bị từ chối giống hệt nhau, nên route không thành công cụ dò sự tồn tại.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_132149) trên partner Referral cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-15). Cả ba lần từ chối đều là **404**. ⚠️ Điều này **mâu thuẫn** với `PARTNER_API_CLIENT_HEALTH_MSP_010` bước 3, nơi vẫn kỳ vọng **400** cho id sai định dạng (BUG-API-042): dưới hợp đồng 404-đồng-nhất hiện tại thì chính một cái 400 mới là lỗ rò mà TC này đi canh. Cần re-scope _010 và đọc lại BUG-API-042 trước khi coi đó là defect.

### API · COMMISSIONS_PAYOUTS

> Spec (xác nhận 2026-06-30): endpoint commission ĐÃ CÓ (/v1/sa/commissions + /approve /mark-paid /dispute /clawback, /v1/partner/portal/commissions + /summary /dispute, /v1/sa/rate-table). VẮNG: waiver, spiff, approve-payout, payout-batch.
> **Model tạo commission v1 (LLD `commission-recurring-accrual`, SHIPPED — cập nhật 2026-09-30):** commission row tạo bởi **ACCRUAL từ `payment.gateway.payment.succeeded`** (→ status `ACCRUED`), **KHÔNG** phải win pipeline. Điều kiện để có row: `COMMISSION_ACCRUAL_ENABLED=true` + deal **referral/co-sell** đã WON (reseller bị loại) có `goLiveAt` + event payment-succeeded trong `goLiveAt + 12mo`. Clawback là **refund-driven 100%** (`payment.refunded` → adjustment), không phải "50% khi churn". **Band NN/EN/EE và waiver/payout-batch KHÔNG build ở v1.** Các TC lifecycle bên dưới bị chặn bởi accrual flow này (flag + trigger payment), không phải DEAL_018.

#### PARTNER_API_COMMISSIONS_PAYOUTS_001
**ĐỀ NGHỊ BỎ (2026-11-17): v1 không có bậc EE nên không có "rate thấp nhất" để kiểm; rate cố định đã được PARTNER_API_COMMISSIONS_PAYOUTS_025 phủ.**
**Ghi chú (SUPERSEDED bởi v1 — VIẾT LẠI):** "renewal EE → rate thấp nhất" test **band** EE — bậc thấp nhất của taper NN→EN→EE. **v1 SHIPPED không có band** (LLD `commission-recurring-accrual` §13): 1 flat rate deal-stamped, không có bậc EE, không taper theo vòng đời deal. Không có "rate thấp nhất" để assert. → DROP, hoặc re-scope về flat-rate accrual (đã cover ở TENANT_PROVISIONING_ATTRIBUTION_005/006). **Lưu ý:** commission tạo bởi accrual `payment.gateway.payment.succeeded`, không phải win pipeline.

#### PARTNER_API_COMMISSIONS_PAYOUTS_002
**Mô tả test:** SA liệt kê commission ledger: GET /sa-partners-api/v1/sa/commissions trả về ledger phân trang, lọc được, đúng cấu trúc.
**Các bước:**
1. GET /v1/sa/commissions (page=1, limit=5).
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}.
2. Verify phân trang.
   → Expected: page size trả về ≤ limit yêu cầu (5).
3. Verify schema từng entry + không lộ field nhạy cảm (phụ thuộc dữ liệu).
   → Expected: mỗi entry có id + status enum hợp lệ (earned/pending_approval/approved/paid/disputed/clawback/cancelled); không có key password/token/secret. WARN-skip nếu ledger rỗng.
4. Verify lọc theo status chỉ trả entry khớp (phụ thuộc dữ liệu).
   → Expected: status=<status của entry đầu> chỉ trả status đó. WARN-skip nếu rỗng.
**Expected (tổng):** Commission-ledger list trả envelope đúng, phân trang, lọc được, không lộ dữ liệu nhạy cảm.
**Ghi chú:** PASSED. Read-only (không setup/cleanup). **v1:** commission row tạo bởi **accrual** (`payment.gateway.payment.succeeded` → `ACCRUED`), không phải khi deal win — với flag accrual off / không có event payment trên staging thì ledger rỗng hợp lệ → bước 3–4 WARN-skip; contract list vẫn đúng. Lưu ý status enum giờ có `accrued` (thêm vào tập status hợp lệ ở bước 3). Đối trọng negative (invalid filter/pagination) là _017.

#### PARTNER_API_COMMISSIONS_PAYOUTS_003
**Mô tả test:** Partner khiếu nại (dispute) commission ACCRUED của chính mình trên portal (`POST /v1/partner/portal/commissions/{id}/dispute`) → `disputed`, lưu lý do. Các case ngược: dispute lần 2 → 409, lý do trống → 400, commission của partner khác → không tìm thấy và không bị đổi (trả giống id không tồn tại), commission PAID → 400.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal`: 1 deal Referral đã Won CÓ SẴN của partner Referral cố định (cùng điều kiện với _025; không có → BLOCKED). Mỗi commission dưới đây được tạo mới bằng 1 lần giả lập thanh toán 1,200 USD (`POST /v1/sa/admin/test-payment-event`), chờ tới khi có dòng ACCRUED. Có QA approver. Phiên portal của partner Referral (`referral_portal`; phải đúng partner của deal, không thì BLOCKED). 2 commission ACCRUED + 1 commission đã approve và mark PAID.
**Các bước:**
1. Partner dispute commission ACCRUED của mình → DISPUTED.
   → Expected: 200/201; `status=disputed` trong response và khi SA đọc lại; `disputeReason` = lý do đã gửi.
2. Dispute lần 2 → conflict.
   → Expected: 409.
3. Lý do trống bị từ chối, commission không đổi.
   → Expected: lý do "   " → 400; status vẫn `accrued`.
4. Commission của partner khác → không tìm thấy, không bị đổi.
   → Expected: id không tồn tại → 404; commission đang mở của partner khác (lấy từ danh sách SA) → 404, trả giống id không tồn tại (không lộ có tồn tại hay không); status không đổi.
5. Commission PAID không dispute được.
   → Expected: 400; status vẫn `paid`.
**Teardown:** không — các commission ở lại trên deal dùng chung (mỗi lần chạy: 1 DISPUTED, 1 ACCRUED, 1 PAID).
**Expected (tổng):** partner chỉ dispute được commission đang mở của chính mình, 1 lần, phải có lý do.
**Ghi chú:** FAILED 2026-11-05 (TC 2060303, run_20261105_154559), chỉ ở bước 4 (**BUG-API-066**, Open, log 2026-11-06): cả id không tồn tại lẫn commission của partner khác đều trả **400** "Commission … not found" thay vì 404 — 2 trường hợp trả giống nhau nên không lộ thông tin, nhưng mã lỗi trái với chính message của nó. Bước 1–3 và 5 pass. Bước 4 soft-collect. Hết BLOCKED ngày 2026-11-05: đã tạo được commission thật qua công cụ test của BE (trước đó BLOCKED vì chưa có commission id).

#### PARTNER_API_COMMISSIONS_PAYOUTS_004
**Ghi chú (BLOCKED):** Waiver product-failure POST /v1/partner/commissions/:id/waiver vắng khỏi spec (2026-06-30). Unblock khi BE ship endpoint waiver.

#### PARTNER_API_COMMISSIONS_PAYOUTS_005
**Ghi chú (BLOCKED):** Endpoint quyết định waiver / event final-outcome vắng (không có waiver path, 2026-06-30). Cặp với _004/_012.

#### PARTNER_API_COMMISSIONS_PAYOUTS_006
**Mô tả test:** SA upsert một commission rate (POST /sa-partners-api/v1/sa/rate-table): rate mới được lưu in-place, giá trị cũ giữ trong previousRate (version 1 cấp); không tạo row trùng.
**Chuẩn bị (điều kiện tiên quyết):** GET rate table; chọn 1 combo ĐÃ tồn tại (tier, dealType, commissionType) + capture rate gốc và clawbackWindowDays. Đăng ký teardown RESTORE rate gốc (không có endpoint DELETE nên test không bao giờ tạo combo mới).
**Các bước:**
1. Upsert CÙNG combo với rate mới.
   → Expected: accepted (HTTP 201, envelope statusCode 200); có message.
2. Verify rate mới được lưu + giá trị cũ giữ trong previousRate (version trail).
   → Expected: stored rate == rate mới; previousRate.rate == rate gốc; combo (tier/dealType/commissionType) không đổi.
3. Verify GET phản ánh rate mới VÀ combo vẫn đúng MỘT row (in-place, không trùng).
   → Expected: đúng 1 row khớp với rate mới + cùng _id.
4. Upsert lại lần 2 (rate mới thứ 2) — probe hành vi repeat (mutating action).
   → Expected: update in-place — vẫn 1 row; rate == giá trị thứ 2; previousRate advance sang giá trị thứ 1 (không phải create trùng).
**Teardown:** restore rate gốc của combo.
**Expected (tổng):** Upsert lưu rate mới in-place, version giá trị cũ qua previousRate, không bao giờ nhân đôi combo.
**Ghi chú:** PASSED. Endpoint là POST /v1/sa/rate-table (plan ghi "PUT /internal/commission/rates" — PUT→POST, path đổi tên). rate ràng buộc 0..1. Phía "cached" (Redis invalidation) là internal / không observe qua API (xem _014). Mutating upsert → không có TC idempotency create-trùng riêng (repeat là in-place, verify ở bước 4). Đối trọng negative là _018.

#### PARTNER_API_COMMISSIONS_PAYOUTS_007
**Ghi chú (BLOCKED):** "approve over threshold" hai người duyệt cần /v1/sa/commissions/{id}/approve-payout (dual approval), vắng khỏi spec — chỉ có một POST /{id}/approve đơn. Cũng cần một commission record.

#### PARTNER_API_COMMISSIONS_PAYOUTS_008
**Ghi chú (BLOCKED):** Endpoint referral-attribution vắng (0 referral path, 2026-06-30) + TTL 40 ngày cần điều khiển đồng hồ. Cùng gốc với REFERRAL_ATTRIBUTION_003.

#### PARTNER_API_COMMISSIONS_PAYOUTS_009
**Ghi chú (BLOCKED):** Endpoint referral-link vắng (0 referral path, 2026-06-30). "Signup qua referral-link → notification + trigger commission" cần referral path.

#### PARTNER_API_COMMISSIONS_PAYOUTS_010
**Mô tả test:** SA thu hồi (clawback) 1 commission đã PAID (clawback thủ công, `POST /v1/sa/commissions/{id}/clawback`) → `clawback`, thu hồi toàn bộ số tiền net, lưu lý do. Các case ngược trên cùng commission: chưa PAID → 400, vượt số tiền net → 400, clawback lần 2 → 400.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal`: 1 deal Referral đã Won CÓ SẴN của partner Referral cố định (cùng điều kiện với _025; không có → BLOCKED). Mỗi commission dưới đây được tạo mới bằng 1 lần giả lập thanh toán 1,200 USD (`POST /v1/sa/admin/test-payment-event`), chờ tới khi có dòng ACCRUED. Có QA approver. 1 commission ACCRUED.
**Các bước:**
1. Clawback khi còn ACCRUED (chưa trả) bị từ chối.
   → Expected: 400 ("Clawback can only be applied to PAID commissions"); status vẫn `accrued`.
2. Approve rồi mark paid → PAID.
   → Expected: approval-config (1 approver = QA approver) + approver approve → 200/201; mark-paid → 200/201; status `paid`.
3. Clawback vượt số tiền net bị từ chối.
   → Expected: `clawbackAmountCents` = net + 1 → 400; status vẫn `paid`.
4. Clawback kèm lý do → CLAWBACK, toàn bộ số tiền net.
   → Expected: 200/201; status `clawback`; `clawbackAmountCents` = số tiền net (đơn vị nguyên, ADR 029); `clawbackReason` = lý do đã gửi.
5. Clawback lần 2 bị từ chối (không còn PAID).
   → Expected: 400, message có chữ PAID; status vẫn `clawback`.
**Teardown:** không — commission đã clawback ở lại trên deal dùng chung.
**Expected (tổng):** chỉ commission PAID mới clawback được, 1 lần, tối đa bằng số tiền net.
**Ghi chú:** PASSED 2026-11-05 (TC 2060310, run_20261105_154435). Đổi phạm vi ngày 2026-11-05 sang clawback THỦ CÔNG: clawback tự động bản v1 chạy theo refund (`payment.gateway.payment.refunded` → 1 dòng điều chỉnh trừ 100%) mà công cụ test của BE chỉ gửi `payment.succeeded`, nên chưa cover nhánh refund. Clawback lần 2 trả 400 chứ không phải 409: BE kiểm "còn PAID không" trước khi đổi; 409 chỉ khi 2 clawback chạy tranh nhau. Nhánh thủ công không kiểm cửa sổ clawback (origin/v26 2026-11-04). Bản gốc (PRD "clawback 50% khi churn trong 12 tháng") đã bị v1 thay thế.

#### PARTNER_API_COMMISSIONS_PAYOUTS_011
**Mô tả test:** Thanh toán trên khách của deal **reseller** đã WON KHÔNG sinh commission. G5 Q8/Q28: reseller hưởng margin giá sỉ, không bao giờ có commission (`ACCRUABLE_DEAL_TYPES = {REFERRAL, CO_SELL}`). Đổi phạm vi từ "reseller churn → không clawback": không có dòng commission thì không có gì để clawback.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (API giả lập thanh toán chỉ nhận `x-api-key` nội bộ; thiếu thì BLOCKED). Có sẵn 1 deal reseller đã WON và đã có tenant trên staging (các lần win E2E của partner Channel dùng chung) — tìm lúc chạy, không có thì BLOCKED. Deal Referral đã Won của module (fixture `won_referral_deal`) dùng làm đối chứng.
**Các bước:**
1. Ghi lại số dòng commission của deal reseller.
   → Expected: ghi lại được (0 với deal sạch).
2. Thanh toán trên khách reseller (`POST /v1/sa/admin/test-payment-event`, 1,200 USD), rồi 1 thanh toán đối chứng trên khách Referral đã Won.
   → Expected: cả hai trả 200.
3. Thanh toán đối chứng sinh commission; thanh toán reseller thì không.
   → Expected: invoice đối chứng có 1 dòng trên deal Referral (chứng minh event trước đã được xử lý); số dòng của deal reseller không đổi và không dòng nào mang invoice reseller.
**Teardown:** không cần cho deal reseller (không ghi gì); fixture Referral tự dọn.
**Expected (tổng):** reseller không bao giờ nhận dòng commission từ thanh toán của khách.
**Ghi chú:** Chưa chạy từ 2026-11-05 — để sau: làm flow Referral (_025) trước, dev đang làm lại workflow Reseller (deal reseller trả 403 capability_required). Thanh toán đối chứng giờ dùng deal Referral có sẵn do `won_referral_deal` chọn. Trước đó: BLOCKED 2026-11-02/03 (TC 2060311) do **BUG-API-060** (cùng fixture với _025). Viết ngày 2026-11-02; chờ API key nội bộ để chạy lần đầu. BE ghi log bỏ qua là `accrual_skip` / `accrual_no_won_deal` — không assert (log không đọc được qua API).
#### PARTNER_API_COMMISSIONS_PAYOUTS_012
**Ghi chú (BLOCKED):** Endpoint SLA/quyết định waiver + ledger-credit vắng (không có waiver path, 2026-06-30). Cặp với _004/_005.

#### PARTNER_API_COMMISSIONS_PAYOUTS_013
**Ghi chú (BLOCKED):** Programme SPIFF POST /internal/commission/spiff vắng khỏi spec (0 spiff path, 2026-06-30).

#### PARTNER_API_COMMISSIONS_PAYOUTS_014
**ĐÃ PHỦ (2026-11-17) bởi PARTNER_API_COMMISSIONS_PAYOUTS_006 (cập nhật rate table được lưu và đọc lại đúng) và PARTNER_UI_SA_PARTNER_MODULE_009; riêng việc xoá cache Redis không có API để quan sát.**
**Ghi chú (BLOCKED):** POST /v1/sa/rate-table đã có (bản update), nhưng "rate cache Redis bị invalidate" là một side-effect internal không có API để quan sát. Re-scope thành "update bền vững + phản ánh ở lần đọc kế tiếp" (chồng với _006), hoặc giữ blocked cho assertion cache-invalidation theo nghĩa đen.

#### PARTNER_API_COMMISSIONS_PAYOUTS_015
**Mô tả:** Ledger commission của hai partner tách biệt. Plan ghi "Pack vs Channel"; staging không có loại partner Pack, nên dùng hai partner cố định khác loại — Referral và Channel: ledger portal của mỗi bên chỉ có dòng của mình, không dòng nào nằm ở cả hai, và ledger SA lọc theo từng partner liệt kê đúng các dòng portal của partner đó.
**Setup (điều kiện):** Session portal của partner Referral và Channel cố định; cả hai đã có commission (không thì BLOCKED). Chỉ đọc.
**Các bước:**
1. Đọc toàn bộ ledger portal của từng partner.
   → Kỳ vọng: `partnerId` của mọi dòng là partner đó.
2. So hai ledger.
   → Kỳ vọng: không có id commission nào nằm ở cả hai.
3. GET /v1/sa/commissions?partnerId= cho từng partner.
   → Kỳ vọng: đúng các id trong ledger portal của partner đó.
**Teardown:** không có — chỉ đọc.
**Kỳ vọng tổng:** doanh thu của partner này không bao giờ hiện trong, hay rò sang, ledger của partner khác.
**Ghi chú:** PASS 2026-11-17 (TC 2060315; Referral 56 dòng, Channel 3). Trước đây BLOCKED vì chưa có commission nào (accrual giờ đã chạy trên staging — COMMISSIONS_PAYOUTS_025).

#### PARTNER_API_COMMISSIONS_PAYOUTS_016
**Mô tả:** Toàn bộ chuỗi CRUD payout account mà partner admin sở hữu — list, add, promote primary, remove — và sau MỖI call đều rà response tìm số tài khoản, routing number, IBAN thô đã gửi lên. GET/POST /sa-partners-api/v1/partner/portal/bank-accounts, PATCH …/{accountId}/primary, DELETE …/{accountId}.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET danh sách payout account.
   → Mong đợi: HTTP 200, list rỗng — nếu không thì các bước add phía dưới không chứng minh được gì.
2. POST một account US `bank_transfer` đầy đủ (mọi field bắt buộc + tuỳ chọn).
   → Mong đợi: HTTP 201; mọi field không nhạy cảm echo nguyên vẹn; `payoutMethod` thuộc (bank_transfer|swift|wise|paypal); `status` = `unverified`; có `accountNumberMasked`, kết thúc bằng đúng 4 số cuối thật và KHÔNG bằng số đầy đủ.
3. GET lại danh sách.
   → Mong đợi: đúng 1 account và nó là `isPrimary` — account duy nhất phải là đích nhận tiền. Không có field `accountNumber`/`routingNumber`/`iban` thô, và không có GIÁ TRỊ nào của chúng ở bất kỳ đâu trong body.
4. POST account thứ hai khác hẳn (SWIFT/IBAN), rồi PATCH nó thành primary.
   → Mong đợi: có `ibanMasked` và không phải IBAN đầy đủ; PATCH trả về CẢ HAI account và đúng một cái mang `isPrimary` — cái vừa promote. Việc hạ cái cũ xảy ra trong cùng một write atomic.
5. DELETE account không phải primary.
   → Mong đợi: HTTP 200 chỉ còn account kia, vẫn primary.
6. DELETE account cuối cùng (chính là primary).
   → Mong đợi: HTTP 200, list rỗng — primary được xoá khi nó là cái cuối cùng.
**Teardown:** xoá mọi tài khoản payout đang có (TC đã assert danh sách rỗng lúc bắt đầu).
**Mong đợi (tổng thể):** chuỗi chạy trọn vẹn và không định danh ngân hàng thô nào bị trả về.
**Ghi chú:** PASS (FAIL 1 lần ở lần chạy đầu, không tái hiện được: chạy lại 2 lần + làm tay đều đúng) 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. **Note BLOCKED cũ sai một nửa, đúng một nửa.** Sai: nó ghi "không có endpoint payout/banking" — `/v1/partner/portal/bank-accounts` có thật và đủ cả 4 route. Đúng: CSFLE *mã hoá at-rest* là thuộc tính lưu trữ, vẫn không xác nhận được qua API. Cái TC này chứng minh là **nửa quan sát được qua API** của §9.3 — định danh thô không bao giờ bị trả về, assert bằng cách rà từng response tìm đúng dãy số đã gửi, chứ không chỉ kiểm tên field vắng mặt (`toBankAccountView` strip `accountNumber`/`routingNumber`/`iban`). Mã hoá at-rest vẫn cần review DB/infra. Guard 409 khi xoá primary nằm ở _021, guard trùng ở _022.

#### PARTNER_API_COMMISSIONS_PAYOUTS_017
**Mô tả test:** Đối trọng negative của _002 (commission ledger): filter/pagination không hợp lệ bị từ chối với code đúng (không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/commissions với param đang test)
1. Bad status enum ('bogus') → **400** 'status must be one of'.
2. Malformed partnerId ('not-an-id') → **400** 'partnerId must be a mongodb id'.
3. page=0 → **400** 'skip must be a non-negative integer'.
4. page=-1 → **400** 'skip must be a non-negative integer'.
5. limit over max (999999) → **400** 'limit must not exceed 100'.
6. limit=0 → **200** (default lenient — observe, không 5xx).
**Expected (tổng):** Filter/pagination không hợp lệ đã validate → 400; limit=0 default gracefully; không bao giờ 5xx.
**Ghi chú:** PASSED. Dòng negative mới ghép với _002 (GET read-only → không có TC idempotency). limit=0 bị default lenient (200) — điểm weak-validation cần confirm với BE.

#### PARTNER_API_COMMISSIONS_PAYOUTS_018
**Mô tả test:** Đối trọng negative của _006 (rate upsert): input không hợp lệ bị từ chối 400 + message field-level TRƯỚC khi ghi (không tạo/sửa combo nào). Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một POST /v1/sa/rate-table với field đang test bị lỗi)
1. Invalid tier enum ('platinum') → **400** 'tier must be one of'.
2. Invalid dealType enum ('wholesale') → **400** 'dealType must be one of'.
3. Invalid commissionType enum ('bogus') → **400** 'commissionType must be one of'.
4. Missing tier → **400** 'tier must be one of'.
5. Missing dealType → **400** 'dealType must be one of'.
6. Missing commissionType → **400** 'commissionType must be one of'.
7. Missing rate → **400** message có "rate must".
8. Negative rate (-0.1) → **400** 'rate must not be less than 0'.
9. Rate over 1 (1.5) → **400** 'rate must not be greater than 1'.
10. Non-numeric rate ('abc') → **400** 'rate must be a number'.
**Expected (tổng):** Mọi upsert rate không hợp lệ bị từ chối 400 và không có gì được lưu (rate phải 0..1). Không cần teardown (không ghi).
**Ghi chú:** PASSED. Dòng negative mới ghép với _006.

#### PARTNER_API_COMMISSIONS_PAYOUTS_021
**Mô tả:** Cặp negative của _016, phủ ba lớp từ chối trên các route payout: validate DTO, guard trạng thái, và phân quyền admin-only chứng minh bằng một session `viewer` thật.
**Setup (điều kiện):** Session ADMIN của partner Referral cố định (chưa có tài khoản payout nào — nếu có thì BLOCKED), cộng session của member test Viewer cố định của nó (`test_members.referral`, SA reset).
**Các bước:**
1. POST account thiếu lần lượt từng field bắt buộc (`label`, `accountHolderName`, `bankName`, `countryCode`, `currency`, `payoutMethod`).
   → Mong đợi: HTTP 400 mỗi lần, và message nêu đúng tên field thiếu.
2. POST với `payoutMethod='carrier_pigeon'`.
   → Mong đợi: HTTP 400 liệt kê bank_transfer|swift|wise|paypal.
3. Thêm 2 account, rồi DELETE cái PRIMARY trong khi cái kia vẫn còn.
   → Mong đợi: HTTP 409 — không được để partner mất đích nhận tiền đã chọn.
4. DELETE và PATCH …/primary với account id ma.
   → Mong đợi: 4xx cả hai, không bao giờ 2xx và không bao giờ 5xx.
5. Dùng session VIEWER gọi cả bốn route.
   → Mong đợi: HTTP 403 tất cả, và các write bị từ chối không tạo ra account nào.
**Teardown:** TC xoá mọi tài khoản payout nó đã thêm.
**Mong đợi (tổng thể):** mọi payload sai, mọi chuyển trạng thái phi pháp và mọi caller không phải admin đều bị từ chối.
**Ghi chú:** PASS 2026-11-03 trên member test cố định — trước đó TC mời một user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC) và còn bị giới hạn số lời mời. Trước đây: PASSED. Đo 2026-09-23: cả sáu field bắt buộc thiếu → 400 nêu đúng tên; enum sai → 400 liệt kê đủ 4 method; xoá primary khi còn cái khác → **409**; id ma → **404** cả DELETE lẫn PATCH; viewer → **403** cả bốn route. Bước 5 chính là case "role khác" của rule 5, và được chứng minh bằng login thật chứ không phải đọc guard.

#### PARTNER_API_COMMISSIONS_PAYOUTS_022
**Mô tả:** Rule 8 (duplicate/idempotency) tách thành TC riêng: thêm cùng một payout account hai lần.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. POST lại đúng payload đó lần hai.
   → Mong đợi: HTTP 400 báo account đã có trên hồ sơ, VÀ partner vẫn chỉ giữ đúng MỘT account.
2. POST cùng số tài khoản nhưng khác khoảng trắng (` 0001 2345 6789 `).
   → Mong đợi: cũng bị bắt là trùng — guard so sánh giá trị đã chuẩn hoá, không phải chuỗi thô. Nếu được nhận thì partner vẫn không được có hai cái.
3. POST một account khác hẳn (SWIFT/IBAN).
   → Mong đợi: được nhận, id mới, hai account trên hồ sơ, và primary vẫn là account đầu tiên.
**Teardown:** xoá mọi tài khoản payout đang có (TC đã assert danh sách rỗng lúc bắt đầu).
**Mong đợi (tổng thể):** gửi lại bị từ chối thẳng và không bao giờ sinh bản ghi thứ hai, trong khi account khác biệt vẫn được nhận.
**Ghi chú:** PASS (FAIL 1 lần ở lần chạy đầu, không tái hiện được: chạy lại 2 lần + làm tay đều đúng) 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Câu trả lời của BE là TỪ CHỐI (không phải idempotent no-op): 400 "This payout account is already on file for the partner". Bước 2 xác nhận `normaliseAccountField` bỏ định dạng trước khi so. Bước 3 tồn tại để chứng minh guard **đúng** chứ không phải **quá rộng** — một guard từ chối tất cả thì vẫn pass bước 1–2.

#### PARTNER_API_COMMISSIONS_PAYOUTS_019
**Mô tả:** GET /sa-partners-api/v1/sa/commissions/summary — bốn tổng cents trên toàn bộ partner. Assert envelope, kiểu dữ liệu, dấu, và rằng các tổng không mâu thuẫn với sổ mà nó tổng hợp.
**Setup (tiền điều kiện):** Không có — chỉ đọc.
**Các bước:**
1. GET summary.
   → Mong đợi: HTTP 200; `data` có totalEarnedCents, totalPendingCents, totalPaidCents, clawbackExposureCents; `message` không rỗng.
2. Kiểm từng tổng.
   → Mong đợi: là `int` (không bao giờ float — cents tích luỹ sai số làm tròn trên cả sổ là lỗi thật, và không bao giờ bool) và `>= 0`, kể cả clawback exposure vốn là độ lớn dương.
3. Kiểm vật liệu credential.
   → Mong đợi: không có key password/token/secret/credential.
4. Đối chiếu với GET /v1/sa/commissions.
   → Mong đợi: nếu sổ rỗng thì mọi tổng phải bằng 0 — một con số không có dòng nào đứng sau là con số bịa. Nếu sổ có dòng thì ít nhất một tổng > 0 và totalPaidCents <= totalEarnedCents.
**Teardown:** không có.
**Mong đợi (tổng thể):** summary đúng định dạng, không âm, và suy ra từ sổ.
**Ghi chú:** PASSED. Đo 2026-09-23: cả bốn tổng bằng 0, và sổ rỗng — nhất quán. Không thể assert một con số cụ thể (commission chỉ accrue sau lần thanh toán đầu của tenant, xem G1), và đó chính là lý do bước 4 tồn tại: nó là thứ sẽ bắt được một summary ngừng đọc sổ, và vẫn còn ý nghĩa khi commission thật xuất hiện.

#### PARTNER_API_COMMISSIONS_PAYOUTS_023
**Mô tả:** Cặp negative của _019, và là nơi phủ GET /v1/sa/commissions/{id}. Automation không tạo được commission (G1), nên mọi case của route đó đều là từ chối.
**Setup (tiền điều kiện):** Không có — chỉ đọc.
**Các bước:**
1. GET /v1/sa/commissions/{ghost id}.
   → Mong đợi: 4xx — không bao giờ 200 kèm record, không bao giờ 5xx.
2. GET /v1/sa/commissions/not-an-id.
   → Mong đợi: HTTP 400.
3. GET /v1/sa/commissions/summary lần nữa, coi `summary` như một id theo nghĩa đen.
   → Mong đợi: HTTP 200 kèm các tổng — `summary` khai trước `:id` và không bao giờ được để `:id` nuốt mất.
4. List với status='bogus', partnerId='not-an-id', rồi ghost partnerId.
   → Mong đợi: 400, 400, rồi 200 với total = 0.
**Teardown:** không có.
**Mong đợi (tổng thể):** mọi id và filter không hợp lệ đều bị từ chối, và kết quả rỗng được phân biệt với lỗi.
**Ghi chú:** PASSED. Đo 2026-09-23: ghost id → 400, id sai định dạng → 400, `summary` vẫn resolve về route riêng của nó, status sai → 400, partnerId sai định dạng → 400, ghost partnerId → 200 rỗng. Bước 3 canh một lỗi hồi quy thứ tự route mà nếu không có thì sẽ vô hình: nếu `:id` bị khai trước, `summary` sẽ bắt đầu trả "commission not found" và dashboard SA đơn giản là trống trơn.

#### PARTNER_API_COMMISSIONS_PAYOUTS_020
**Mô tả:** Partner đọc sổ commission của chính mình (GET /sa-partners-api/v1/partner/portal/commissions). Sổ rỗng là câu trả lời đúng với mọi partner trên staging, nên TC assert những tính chất sống sót qua điều đó chứ không assert nội dung.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET sổ.
   → Mong đợi: HTTP 200; envelope {statusCode, data[], total, message}; `total` không nhỏ hơn số dòng trả về; không dòng nào có key password/token/secret/credential.
2. Filter theo cả tám status (earned, accrued, pending_approval, approved, paid, disputed, clawback, cancelled).
   → Mong đợi: HTTP 200 mỗi lần, và dòng nào trả về cũng mang đúng status được hỏi.
3. GET /portal/commissions/summary rồi đối chiếu với bước 1.
   → Mong đợi: có đủ bốn tổng cents, và nếu sổ rỗng thì MỌI tổng phải bằng 0 — một con số không có dòng nào đứng sau là con số bịa. Nếu sổ có dòng thì ít nhất một tổng > 0.
4. Lặp lại bước 1 nhưng truyền `partnerId` của người khác vào query.
   → Mong đợi: `total` không đổi — controller lấy partnerId từ JWT hai lần và không bao giờ từ query.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Mong đợi (tổng thể):** sổ bị chặn phạm vi theo JWT, enum được nối đủ, và khớp với summary của chính nó.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. Không có commission nào trên toàn staging — một dòng chỉ accrue sau lần thanh toán đầu của tenant đã provision (G1) — nên NỘI DUNG sổ là bất khả và TC nói thẳng điều đó thay vì giả vờ. Bước 3 là bước còn giữ giá trị khi commission xuất hiện: nó so hai view của cùng một dữ liệu chứ không kiểm một hằng số, nên sổ rỗng mà tổng khác 0 thì fail hôm nay, và summary trôi lệch thì fail về sau. Bước 2 không chứng minh được filter THU HẸP trên sổ rỗng, nhưng chứng minh được một status hợp lệ không bị từ chối — đúng thứ sẽ hỏng nếu enum trôi khỏi schema.

#### PARTNER_API_COMMISSIONS_PAYOUTS_024
**Mô tả:** Cặp negative của _020: status ngoài enum, và phân trang vô nghĩa.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET sổ với status='bogus'.
   → Mong đợi: HTTP 400 liệt kê đủ tám status hợp lệ.
2. GET sổ với limit=-1, limit=0, page='abc'.
   → Mong đợi: HTTP 400 cả ba.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Mong đợi (tổng thể):** mọi status và giá trị trang không hợp lệ đều bị từ chối.
**Ghi chú (FAILED — chủ đích, BUG-API-030):** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: Bước 1 pass. Bước 2 fail — `limit=-1` bị từ chối đúng với 400 ("Invalid pagination: limit must be a positive integer") nhưng `limit=0` và `page='abc'` đều trả 200. Cả hai trả 0 dòng, nhưng chỉ vì sổ rỗng: giá trị đó được CHẤP NHẬN chứ không bị từ chối, nên số dòng không chứng minh gì về guard. Đây là endpoint **thứ năm** cùng root cause sau BUG-API-025 (/v1/sa/deals), 026 (/portal/modules), 027 (/portal/clients) và 028 (/v1/sa/partner-attributions). Năm lần bỏ sót độc lập đúng cùng hai giá trị là điều không hợp lý — đây là một validator phân trang dùng chung, sửa một lần nên đóng được cả năm. Cần BE xác nhận.


#### PARTNER_API_COMMISSIONS_PAYOUTS_025
**Mô tả test:** Thanh toán của khách trên deal Referral đã Won sinh ĐÚNG 1 commission (rate × số tiền), sau đó SA approve và mark paid. G5 Q16: partner referral hưởng % trên mỗi lần khách thanh toán trong 12 tháng đầu. Các trường hợp đối chứng chạy chung TC vì cần cùng khách đã Won: gửi lại cùng invoice (idempotent), thanh toán ngoài cửa sổ 12 tháng, thanh toán cho tenant không có deal Won, và mark-paid trước khi approve.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal` chọn 1 deal Won CÓ SẴN của partner Referral cố định (`test_members.referral.partner_id`) — không tạo gì mới. Deal đạt khi: `won` + `referral`; `provisioningState=resolved`, có `wonTenantId` + `goLiveAt` (deal assign-tenant của TC khác không có provisioningState); đã khoá `commissionRate`; Won từ ≥ 24 giờ trước (không lấy deal mà TC khác trong cùng lượt chạy vừa win); `goLiveAt` + 12 tháng còn ≥ 30 ngày; tenant không có deal Won nào khác (BE không sinh commission — `accrual_multiple_won_deals`); không có commission kiểu cũ (dòng không có `invoiceId`). Lấy deal mới nhất đạt điều kiện; không có → **BLOCKED ở setup**. Có QA approver.
**Các bước:**
1. Giả lập thanh toán 1,200 USD trên khách đã Won (`POST /v1/sa/admin/test-payment-event`, `amountMinorUnits=120000`, `invoiceId` unique).
   → Expected: 200.
2. Có 1 commission ACCRUED = rate × số tiền.
   → Expected: đúng 1 dòng cho invoice trên deal (`GET /v1/sa/commissions?dealId=`, poll ≤ 90 giây): `status=accrued`, `currency=USD`, `basisCents=1200` (đơn vị nguyên, ADR 029), `rate` = rate đã khoá của deal, `grossAmountCents = round(1200 × rate)`.
3. Gửi lại cùng invoice, 1 thanh toán có ngày `goLiveAt + 400 ngày`, 1 thanh toán cho tenant không có deal Won, rồi 1 thanh toán đối chứng.
   → Expected: cả bốn trả 200 (200 chỉ chứng minh event đã gửi).
4. Chỉ thanh toán đối chứng sinh commission; không có gì khác được ghi.
   → Expected: đối chứng có 1 dòng (chứng minh các event trước đã được xử lý); invoice gửi lại vẫn chỉ 1 dòng; thanh toán ngoài cửa sổ 0 dòng; tenant không có deal Won không có dòng nào.
5. mark-paid trước khi approve bị từ chối.
   → Expected: `POST /v1/sa/commissions/{id}/mark-paid` → 400 (phải APPROVED trước).
6. Approver được gán approve commission.
   → Expected: `PUT …/approval-config` (1 approver = QA approver), approver gọi `POST …/approve` → 200/201; status `approved`.
7. mark-paid kèm mã thanh toán → paid.
   → Expected: 200/201; status `paid`; lưu `paymentRef`.
**Teardown:** không — deal là data dùng chung. Mỗi lần chạy để lại 1 commission PAID (invoice A) và 1 commission ACCRUED đối chứng trên deal được chọn.
**Expected (tổng):** 1 lần thanh toán sinh đúng 1 commission theo rate đã khoá, và đi accrued → approved → paid; thanh toán không hợp lệ không sinh gì.
**Ghi chú:** PASSED 2026-11-05 (TC 2060325, run_20261105_140735) trên deal có sẵn 6ae9aad6… (tenant 000426, rate 0.12; 5 deal đạt điều kiện trong 344 deal Won), ~14 giây. Đổi setup ngày 2026-11-05 sang dùng deal có sẵn: deal mới win chỉ 'resolved' sau ~20-28 phút (**BUG-API-060**) nên fixture tạo deal mới luôn BLOCKED. Trước đó: BLOCKED 2026-11-02/03 (TC 2060325) do **BUG-API-060**: deal Won của fixture vẫn 'awaited' và chưa có goLiveAt sau 120 giây chờ, nên chưa giả lập thanh toán. Viết ngày 2026-11-02 dựa trên công cụ test tạm của BE (commit `141bee5`, 2026-10-16); chờ API key nội bộ để chạy lần đầu. Chưa cover: clawback do refund (công cụ chỉ gửi `payment.succeeded`) và việc partner xem dòng commission trên portal (partner throwaway không login được vì lời mời giờ gửi link kích hoạt qua mail).

#### PARTNER_API_COMMISSIONS_PAYOUTS_026
**Mô tả test:** Approver nằm trong chain REJECT 1 commission → `disputed` (BE không có status "rejected"); người ngoài chain không reject được. SA dispute 1 commission APPROVED → `disputed`; dispute lần 2 → 409.
**Chuẩn bị (điều kiện tiên quyết):** Có `SA_INTERNAL_API_KEY` (thiếu thì BLOCKED). Fixture `won_referral_deal`: 1 deal Referral đã Won CÓ SẴN của partner Referral cố định (cùng điều kiện với _025; không có → BLOCKED). Mỗi commission dưới đây được tạo mới bằng 1 lần giả lập thanh toán 1,200 USD (`POST /v1/sa/admin/test-payment-event`), chờ tới khi có dòng ACCRUED. Có QA approver. 2 commission ACCRUED.
**Các bước:**
1. Chain là QA approver, SA user khác không reject được.
   → Expected: approval-config (1 approver = QA approver); SA user (ngoài chain) reject → 403; status vẫn `accrued`.
2. Approver reject kèm lý do → DISPUTED.
   → Expected: 200/201; status `disputed`; `disputeReason` = lý do; bước trong chain ghi `rejected`.
3. Commission còn lại được approve → APPROVED.
   → Expected: approval-config + approver approve → 200/201; status `approved`.
4. SA dispute commission APPROVED → DISPUTED.
   → Expected: `POST /v1/sa/commissions/{id}/dispute` → 200/201; status `disputed`; lưu `disputeReason`.
5. Dispute lần 2 → conflict.
   → Expected: 409.
**Teardown:** không — mỗi lần chạy để lại 2 commission DISPUTED trên deal dùng chung.
**Expected (tổng):** chỉ approver trong chain mới reject được; commission bị reject hoặc bị SA dispute đều thành DISPUTED.
**Ghi chú:** PASSED 2026-11-05 (TC 2060326, run_20261105_154435). Chưa cover: "reject khi không có chain → 400" — mọi commission sinh ra đã có sẵn chain 1 người theo cấu hình duyệt chung (requiredApprovers=1, approver = tài khoản SA của automation ngày 2026-11-05), nên không dựng được commission không có chain; bản nháp đầu của bước 1 reject 1 commission "không chain" và nhận 201 vì tài khoản SA đó CHÍNH LÀ approver mặc định.

### API · PARTNER_ACCOUNT_MANAGEMENT

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_001
**Mô tả test:** Kiểm tra contract read-only trên GET /v1/sa/partners: trả 200 với envelope (statusCode/data/total/message) và tuân thủ pagination.
**Chuẩn bị (điều kiện tiên quyết):** SA client đã auth; request trang đầu với limit=5.
**Các bước:**
1. GET /v1/sa/partners?page=1&limit=5.
   → Expected: request đã gửi (HTTP 200 được assert trong client).
2. Verify contract của partner-list API.
   → Expected: statusCode 200; `data` là một list; `total` ≥ 0; có `message`; page size trả về ≤ limit yêu cầu (5).
3. Verify tính toàn vẹn dữ liệu + SA filtering (phụ thuộc dữ liệu).
   → Expected: mỗi partner là một object không rỗng với một id duy nhất; WARN-skip nếu staging có 0 partner.
4. Verify SA isolation / không rò rỉ cross-partner.
   → Expected: chỉ directory scope-SA; WARN-skip khi không có dữ liệu (audit cross-partner sâu áp dụng khi đã có dữ liệu multi-partner).
**Expected (tổng):** Partner list trả về một envelope paginated hợp lệ, scope-SA.
**Ghi chú:** PASSED. Step 3–4 phụ thuộc dữ liệu (staging thường có 0 partner seed → WARN-skip); đối trọng negative pagination là _011.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_002
**Mô tả test:** CRUD create trên POST /v1/sa/partners với name/email/type bắt buộc.
**Chuẩn bị (điều kiện tiên quyết):** dựng một payload partner duy nhất (name/email/type='channel'); cleanup (DELETE) được đăng ký ngay sau khi tạo.
**Các bước:**
1. POST /v1/sa/partners (tạo partner).
   → Expected: request đã gửi.
2. Verify contract create-partner (được chấp nhận + lưu).
   → Expected: HTTP 201 (envelope statusCode 200); message thành công; _id do server cấp và một `code` được sinh (PAR-xxxxxx).
3. Verify record đã tạo khớp request.
   → Expected: name/email/type lưu == đã gửi (không bị đổi ngầm).
4. Verify partner mới bắt đầu ở status 'pending'.
   → Expected: status == 'pending' (chờ SA kích hoạt).
5. Verify partner truy xuất được (GET /v1/sa/partners/{id}).
   → Expected: trả về đúng partner, vẫn 'pending'.
**Teardown:** xóa partner đã tạo.
**Expected (tổng):** Partner pending được tạo, lưu, truy xuất được.
**Ghi chú:** PASSED. Đối trọng negative (field không hợp lệ) là _012; duplicate (cùng email) là _021.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_003
**Mô tả test:** State transition trên POST /v1/sa/partners/{id}/approve: pending -> active với event approval.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner PENDING (assert nó bắt đầu 'pending').
**Các bước:**
1. POST /v1/sa/partners/{id}/approve.
   → Expected: request đã gửi.
2. Verify call approve được chấp nhận.
   → Expected: HTTP 201 (envelope statusCode 200); message thành công; tác động lên cùng partner id.
3. Verify status lật sang 'active' và event approval được ghi.
   → Expected: status 'active'; có approvedAt; có approvedBy.
4. Verify status active bền vững (GET /v1/sa/partners/{id}).
   → Expected: partner fetch về status 'active'.
**Teardown:** xóa partner.
**Expected (tổng):** Partner pending được approve sang active với metadata approval; user activation downstream là event-driven (ngoài phạm vi). Đối trọng negative/illegal-state là _013.
**Ghi chú:** PASSED.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_004
**Mô tả test:** Decline/suspend một partner qua POST /v1/sa/partners/{id}/deactivate (action partner duy nhất mang một reason); reason bắt buộc và được audit-log.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner PENDING; dựng một decline reason duy nhất (tìm được trong audit log).
**Các bước:**
1. Decline partner CÓ một reason.
   → Expected: được chấp nhận; status rời pending/active (→ 'suspended').
2. Verify decline reason được ghi trong audit log (GET /v1/sa/audit-logs, retry tối đa 3× cho eventual consistency).
   → Expected: một audit entry chứa reason duy nhất.
3. Enforce reason bắt buộc: decline ba partner mới với reason absent / rỗng / chỉ toàn whitespace.
   → Expected: mỗi cái bị từ chối với 400/422 (reason bắt buộc + không rỗng).
**Teardown:** xóa các partner đã tạo.
**Expected (tổng):** Decline hoạt động, reason được audit-log, và một reason bắt buộc không rỗng được enforce.
**Ghi chú:** PASSED. Plan gọi đây là "PATCH decline"; BE không expose endpoint decline chuyên dụng, nên POST /deactivate (mang reason) được thực thi. BE enforce reason bắt buộc không rỗng (từng là một gap đã biết, đã được BE fix). Đối trọng negative-id là _014.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_005
**Mô tả test:** Tier change trên POST /v1/sa/partners/{id}/upgrade-tier cập nhật tier lưu VÀ phát một event partner.tier.changed (before/after) — tín hiệu refresh portal/analytics. Cover cả upgrade và downgrade.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner (assert tier mặc định 'registered').
**Các bước:**
1. Upgrade qua tất cả tier: registered→select→advanced→premier (ba call upgrade-tier, mỗi cái với một reason).
   → Expected: mỗi cái HTTP 200; tier lưu thành select, rồi advanced, rồi premier.
2. Verify event upgrade được ghi với before/after + reason.
   → Expected: một event partner.tier.changed cho advanced→premier (before='advanced', after='premier') mang reason thay đổi.
3. Downgrade premier→select phát một event.
   → Expected: HTTP 200, tier 'select'; một event partner.tier.changed ghi before='premier', after='select'.
4. Verify tier cuối bền vững (GET /v1/sa/partners/{id}).
   → Expected: tier fetch về == 'select'.
**Teardown:** xóa partner.
**Expected (tổng):** Tier change (lên và xuống) cập nhật tier lưu và publish một event before/after; refresh portal/analytics là một consumer downstream (ngoài phạm vi).
**Ghi chú:** PASSED. Đối trọng negative (tier không hợp lệ / cùng tier / id sai) là _015.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_006
**Mô tả test:** Enforce reseller sell-price / data-minimization: reseller tự đặt giá cho end-client, và BlazeUp KHÔNG được lưu giá đó. Register reseller deal kèm các field giá end-client thì không được persist.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo partner; pick plan; build payload RESELLER deal nhét field giá end-client (endClientPrice, sellPrice, resellerMarginCents — không định nghĩa trong CreateDealDto).
**Các bước:**
1. Register reseller deal (kèm các field giá end-client).
   → Expected: accepted (HTTP 201, envelope statusCode 200) + id server cấp; dealType == 'reseller'. BE nhận + strip (không reject).
2. Verify response KHÔNG lưu field giá end-client nào.
   → Expected: endClientPrice / sellPrice / resellerMarginCents vắng mặt trong deal lưu.
3. Verify GET follow-up xác nhận giá end-client không được lưu.
   → Expected: GET /v1/sa/deals/{id} không trả các field đó.
**Teardown:** xóa partner cha.
**Expected (tổng):** Giá end-client của reseller không được persist (enforced / data-minimized) — yêu cầu chính là BlazeUp KHÔNG lưu nó.
**Ghi chú:** PASSED. Xác nhận yêu cầu "end-client price không được lưu": CreateDealDto không có field này và BE strip field lạ khi register (nhận 201, bỏ đi). Cùng cơ chế SECURITY_COMPLIANCE_002. Đây là check path REGISTER; đối trọng path UPDATE/PATCH là negative _016. Happy-path reseller register là DEAL_REGISTRATION_PIPELINE_002; idempotency N/A (register trùng = _022).

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_007
**Ghi chú (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] Đây là một JOB nền theo lịch (tính lại tier hàng quý), không phải một API endpoint. Không có endpoint manual-trigger trong bất kỳ service nào để gọi nó theo yêu cầu, nên không thể thực thi qua API automation. Thuộc về unit/integration test của BE (hoặc cần một endpoint trigger QA-only). Lưu ý: thay đổi tier thủ công ĐƯỢC cover bởi _005 (POST /upgrade-tier); TC này cụ thể là job hàng quý tự động. Xác nhận với BE xem có thể expose một endpoint trigger không.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_008
**Ghi chú (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] Phụ thuộc job tính-tier hàng quý (_007): rule "grace quarter khi downgrade" (partner giữ benefit tier hiện tại trong grace period) được áp dụng bởi job theo lịch đó, không phải một endpoint gọi được. Không có API để set đồng hồ/quý hay trigger việc đánh giá grace → không automate được qua API. Lãnh địa unit/integration test của BE. Xác nhận với BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_009
**Ghi chú (BLOCKED):** [BLOCKED — NO API 2026-06-17] Không có endpoint hay field cho việc phân bổ PSM (Partner Success Manager) hay ngưỡng ARR trong bất kỳ spec của 11 service nào (chỉ có carryForwardPolicy không liên quan trong setting-api). Rule "$1.5M ARR → PSM chuyên trách" là một calculation không expose qua API → chưa automate được. Xác nhận với product/BE logic này nằm ở đâu (có thể là một job/calc internal).

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010
**Mô tả test:** Grant một certification (POST /v1/sa/partner-users/{userId}/certifications) = certification earned; phát partner.certification.granted.
**Chuẩn bị (điều kiện tiên quyết):** Member Sales cố định của `run_on` (không mời user); cert sales_certified còn active từ lần chạy trước bị thu hồi trước; sau đó là các bước dưới đây.
**Các bước:**
1. Grant certification (sales_certified, score=95) — certification earned.
   → Expected: HTTP 200 (envelope statusCode 200); status 'active'; có earnedAt + expiresAt; certificationType echo.
2. Verify cert xuất hiện trong cert list của partner (GET /v1/sa/partners/{partnerId}/certifications).
   → Expected: cert đã grant xuất hiện và thuộc về user đã mời.
3. Verify một event 'partner.certification.granted' được ghi (GET /v1/sa/audit-logs, retry tối đa 3×).
   → Expected: một event ghi cert type cho user đó.
**Teardown:** không có gì để xoá — member giữ các bản ghi cert (đã thu hồi); lần chạy sau thu hồi cert còn active trước.
**Expected (tổng):** Certification earned, listed, và event published; re-evaluate tier là downstream (ngoài phạm vi).
**Ghi chú:** PASSED 2026-11-03 (run_20261103_131129) trên member test cố định — partner và member dùng chung, nên các bước kiểm danh sách chỉ xét cert của chính member (user khác cũng có cùng loại, và các lần chạy trước để lại bản ghi đã thu hồi). Trước đó mỗi lần chạy mời một user mới. Trước đó: PASSED. Đối trọng negative (input không hợp lệ) là _020; re-grant duplicate là _022.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_011
**Mô tả test:** Đối trọng negative của _001 (GET list): pagination không hợp lệ được BE validate và từ chối với 4xx (không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/partners với pagination không hợp lệ)
1. page=0 → **4xx** (bị từ chối), không bao giờ 5xx.
2. page=-1 → **4xx** (bị từ chối), không bao giờ 5xx.
3. limit=-5 → **4xx** (bị từ chối), không bao giờ 5xx.
4. limit=999999 (quá max) → **4xx** (bị từ chối), không bao giờ 5xx.
5. page=abc (không phải số) → **4xx** (bị từ chối), không bao giờ 5xx.
**Expected (tổng):** Mọi param pagination không hợp lệ bị từ chối với 4xx và không bao giờ crash endpoint (5xx).
**Ghi chú:** PASSED. BE trả 400 cho tất cả (page=0/-1 trước đây là một HTTP 500 crash — đã được BE fix). Siết từ "chỉ never-5xx" thành assert 4xx giờ khi BE đã validate.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_012
**Mô tả test:** Đối trọng negative của _002 (create): mọi payload không hợp lệ/thiếu bị từ chối với 400 + một field-level error nêu tên field vi phạm, và tạo KHÔNG record. Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một POST /v1/sa/partners với field đang test bị hỏng)
1. Thiếu name → **400**, error đề cập "name", không record.
2. Thiếu email → **400**, error đề cập "email", không record.
3. Thiếu type → **400**, error đề cập "type", không record.
4. Email malformed ('not-an-email') → **400**, error đề cập "email", không record.
5. Name rỗng ('') → **400**, error đề cập "name", không record.
6. Enum type không hợp lệ ('foobar') → **400**, error đề cập "type", không record.
**Expected (tổng):** Mọi payload create không hợp lệ bị từ chối với 400, một message field-level, và không record được lưu.
**Ghi chú:** PASSED.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_013
**Mô tả test:** Đối trọng negative của _003 (approve): ba target approve bất hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo + approve một partner nên nó đã 'active' (target cho case illegal-transition).
**Các bước:** (mỗi case = một POST /v1/sa/partners/{id}/approve)
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → kỳ vọng **404** Not Found, message "not found". **Hiện FAIL** — BE trả 400.
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Partner đã active (illegal transition) → **400** 'cannot be approved' (409 Conflict sẽ chính xác hơn, nhưng 400 được chấp nhận).
**Teardown:** xóa partner.
**Expected (tổng):** Id không tồn tại → 404; malformed id → 400; illegal transition → 400/409. Không bao giờ 5xx.
**Ghi chú:** FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-012**). Gap (case 1): một partner id đúng định dạng nhưng không tồn tại trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 2 & 3 đúng. Xác nhận với BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_014
**Mô tả test:** Đối trọng negative của _004 (deactivate): id không hợp lệ bị từ chối với code đúng; một deactivate lặp lại là idempotent. Tất cả case invalid-id đều chạy (thu thập failure).
**Các bước:** (case 1–2 = POST /v1/sa/partners/{id}/deactivate trên một id sai)
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → kỳ vọng **404** Not Found, message "not found". **Hiện FAIL** — BE trả 400.
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Idempotency: tạo một partner, deactivate nó, rồi deactivate lại.
   → Expected: không bao giờ 5xx; giữ 'suspended' (idempotent no-op, hiện tại 201).
**Teardown:** xóa các partner đã tạo.
**Expected (tổng):** Id không tồn tại → 404; malformed id → 400; deactivate lặp lại là một idempotent no-op (không bao giờ 5xx).
**Ghi chú:** FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-013**). Gap (case 1): một partner id đúng định dạng nhưng không tồn tại trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 2 và quan sát idempotency đúng. Xác nhận với BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_015
**Mô tả test:** Đối trọng negative của _005 (tier change): sáu input không hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng (không phát event). Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner (tier 'registered') làm target valid-id.
**Các bước:** (mỗi case = một POST /v1/sa/partners/{id}/upgrade-tier)
1. Enum tier không hợp lệ ('silver') → **400** 'tier must be one of'.
2. Tier rỗng ('') → **400** 'tier must be one of'.
3. Thiếu tier (không field) → **400** 'tier must be one of'.
4. Cùng tier (đã ở 'registered') → **400** 'already at tier'.
5. Malformed id ('not-an-id') → **400** 'invalid id'.
6. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → kỳ vọng **404** Not Found, message "not found". **Hiện FAIL** — BE trả 400.
**Teardown:** xóa partner.
**Expected (tổng):** Validation / same-tier / malformed → 400; id không tồn tại → 404. Không bao giờ 5xx.
**Ghi chú:** FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-014**). Gap (case 6): một partner id đúng định dạng nhưng không tồn tại trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 1–5 đúng. Xác nhận với BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_016
**Mô tả test:** Đối trọng negative của _006 (cùng enforcement — BlazeUp không lưu giá end-client của reseller) qua entry-point UPDATE/PATCH: không thể SET giá end-client lên một reseller deal đang mở.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo partner; pick plan; register 1 RESELLER deal (mở / editable).
**Các bước:**
1. Update deal kèm 1 field hợp lệ (notes) + các field giá end-client (PATCH /v1/sa/deals/{id}).
   → Expected: HTTP 200; field hợp lệ (notes) được áp; endClientPrice/sellPrice/resellerMarginCents bị strip (không persist).
2. Update CHỈ với các field giá end-client (không có field editable).
   → Expected: HTTP 400 "No editable fields provided" — giá end-client không phải field editable hợp lệ.
3. Verify qua GET.
   → Expected: notes update đã persist; không field giá end-client nào được lưu.
**Teardown:** xóa partner cha.
**Expected (tổng):** Không set được giá end-client của reseller qua update — bị strip khi kèm field hợp lệ, bị reject (400) khi gửi một mình. Không bao giờ persist.
**Ghi chú:** PASSED. Đối trọng negative/update-path của _006 (register path). Whitelist editable của UpdateDealDto (dealType/prospectEmail/prospectPhone/estimatedAcvCents/planId/expectedCloseDate/notes/wonTenantId) không có field giá end-client → bị strip hoặc update bị reject.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_017
**Ghi chú (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] Đây là một JOB nền theo lịch (tính lại tier hàng quý), không phải một API endpoint. Không có endpoint manual-trigger trong bất kỳ service nào để gọi nó theo yêu cầu, nên không thể thực thi qua API automation. Thuộc về unit/integration test của BE (hoặc cần một endpoint trigger QA-only). Lưu ý: thay đổi tier thủ công ĐƯỢC cover bởi _005 (POST /upgrade-tier); TC này cụ thể là job hàng quý tự động. Xác nhận với BE xem có thể expose một endpoint trigger không.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_018
**Ghi chú (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] Phụ thuộc job tính-tier hàng quý (_007): rule "grace quarter khi downgrade" (partner giữ benefit tier hiện tại trong grace period) được áp dụng bởi job theo lịch đó, không phải một endpoint gọi được. Không có API để set đồng hồ/quý hay trigger việc đánh giá grace → không automate được qua API. Lãnh địa unit/integration test của BE. Xác nhận với BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_019
**Ghi chú (BLOCKED):** [BLOCKED — NO API 2026-06-17] Không có endpoint hay field cho việc phân bổ PSM (Partner Success Manager) hay ngưỡng ARR trong bất kỳ spec của 11 service nào (chỉ có carryForwardPolicy không liên quan trong setting-api). Rule "$1.5M ARR → PSM chuyên trách" là một calculation không expose qua API → chưa automate được. Xác nhận với product/BE logic này nằm ở đâu (có thể là một job/calc internal).

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_020
**Mô tả test:** Đối trọng negative của _010 (grant certification): bốn input không hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** Member Sales cố định của `run_on` (không mời user); cert sales_certified còn active từ lần chạy trước bị thu hồi trước; sau đó là các bước dưới đây.
**Các bước:** (mỗi case = một POST /v1/sa/partner-users/{userId}/certifications)
1. Cert type không hợp lệ ('ninja') → **400** 'certificationType must be one of'.
2. Thiếu cert type → **400** 'certificationType must be one of'.
3. Malformed userId ('not-an-id') → **400** 'invalid id'.
4. Ghost userId (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → kỳ vọng **404** Not Found, message "not found". **Hiện FAIL** — BE trả 400 ("User 000… not found").
**Teardown:** không có gì để xoá — member giữ các bản ghi cert (đã thu hồi); lần chạy sau thu hồi cert còn active trước.
**Expected (tổng):** Validation / malformed → 400; userId không tồn tại → 404. Không bao giờ 5xx.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_131129) trên member test cố định — partner và member dùng chung, nên các bước kiểm danh sách chỉ xét cert của chính member (user khác cũng có cùng loại, và các lần chạy trước để lại bản ghi đã thu hồi). Trước đó mỗi lần chạy mời một user mới. Trước đó: FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-015**). Gap (case 4): một userId đúng định dạng nhưng không tồn tại trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 1–3 đúng. Xác nhận với BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_021
**Mô tả test:** Đối trọng idempotency/duplicate của _002 (create): tạo một partner với cùng email hai lần bị từ chối (không có account thứ hai).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner với một email duy nhất (payload được dùng lại cho lần thử duplicate).
**Các bước:**
1. Tạo lại với CÙNG email → 400 duplicate.
   → Expected: HTTP 400, message chứa "already exists".
2. Verify không có account thứ hai được tạo (soi body response bị từ chối).
   → Expected: không có partner id mới (hoặc cùng id) — không có account duplicate.
**Teardown:** xóa partner đã tạo.
**Expected (tổng):** Duplicate cùng-email là một hard 400 reject; không có partner account duplicate.
**Ghi chú:** PASSED.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_022
**Mô tả test:** Case idempotency/duplicate của _010 (cấp certification): cấp lại cùng loại certification cho cùng user không được để lại 2 cert ACTIVE cùng loại. Hành vi thiết kế (BE xác nhận 2026-10-01) = **gia hạn (renewal)**: cert active hiện tại bị thu hồi (`revokeReason=superseded_by_renewal`) và tạo 1 cert active mới.
**Chuẩn bị (điều kiện tiên quyết):** Member Sales cố định của `run_on` (không mời user); cert sales_certified còn active từ lần chạy trước bị thu hồi trước; sau đó là các bước dưới đây.
**Các bước:**
1. Cấp 'sales_certified' (lần đầu, score 90).
   → Expected: cert 'active'.
2. Cấp lại CÙNG loại certification (score 95).
   → Expected: kết quả xác định — renew (2xx) hoặc từ chối (409). Live: **201** (renewal).
3. Lấy danh sách certification của partner.
   → Expected: đúng **1 cert ACTIVE** 'sales_certified'. Với nhánh renewal: cert active là cert mới (score 95) và cert đầu bị `revoked` với `revokeReason = superseded_by_renewal` (tổng cộng 2 bản ghi cùng loại: 1 revoked + 1 active).
**Teardown:** không có gì để xoá — member giữ các bản ghi cert (đã thu hồi); lần chạy sau thu hồi cert còn active trước.
**Expected (tổng):** Cấp lại không bao giờ để lại cert active trùng; renewal thay thế cert cũ.
**Ghi chú:** PASSED 2026-11-04 (TC 2060122) sau khi bước 3 đọc HẾT các trang của danh sách certification: danh sách sắp cũ trước và member cố định có 31 cert, nên cert active mới nằm ngoài trang 1 (20 dòng) và TC đọc ra 0 active ngày 2026-11-03 — lỗi test, không phải lỗi sản phẩm. PASSED 2026-11-03 (run_20261103_131129) trên member test cố định — partner và member dùng chung, nên các bước kiểm danh sách chỉ xét cert của chính member (user khác cũng có cùng loại, và các lần chạy trước để lại bản ghi đã thu hồi). Trước đó mỗi lần chạy mời một user mới. Trước đó: PASSED — verify 2026-10-01 (TC 2060122). **BUG-API-001 đóng — không phải bug (đúng thiết kế).** Trước 2026-10-01 bước 3 đếm MỌI bản ghi cùng loại bất kể status, nên cặp revoked + active mới bị hiểu là "trùng" — false positive của test. Bước 3 giờ chỉ đếm cert `active` và assert vết renewal; đã bỏ `be_gap`.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_023
**Mô tả:** SA cập nhật partner: PATCH /sa-partners-api/v1/sa/partners/{id} lưu mọi field mà UpdatePartnerDto nhận, **chứng minh bằng cách đọc lại partner** chứ không tin response của lệnh ghi.
**Điều kiện tiên quyết:** Có sẵn một partner — tạo qua fixture `seeded_partner` để lệnh DELETE được đăng ký trước mọi assert.
**Các bước:**
1. PATCH partner với 6 field (name, legalName, website, taxId, internalNotes, type).
   → Kỳ vọng: HTTP 200; `_id` trong response đúng partner đã hỏi.
2. GET lại partner.
   → Kỳ vọng: cả 6 field giữ đúng giá trị đã gửi; `type` nằm trong enum (channel|referral|msp|system_integrator).
3. Kiểm bản ghi đúng cấu trúc.
   → Kỳ vọng: có _id/code/email/status/tier; không có key password/token/secret/credential.
4. PATCH lại **y hệt** lần nữa.
   → Kỳ vọng: idempotent — đây là update chứ không phải create, bản ghi không đổi.
**Dọn dẹp:** fixture xoá partner.
**Kỳ vọng tổng thể:** mọi field khai báo đều persist, và lặp lại cùng một update thì không đổi gì.
**Ghi chú:** PASSED. Đọc lại là điểm mấu chốt: nếu chỉ assert response của PATCH thì test vẫn xanh kể cả khi không có gì được lưu.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_024
**Mô tả:** Bản negative của _023: id ma, id sai định dạng, enum ngoài spec, body rỗng, và các field **không có** trong UpdatePartnerDto.
**Điều kiện tiên quyết:** Có sẵn một partner (`seeded_partner`), để nguyên trạng thái **PENDING** — chính status là thứ bước 4 kiểm.
**Các bước:**
1. PATCH với id ma, rồi id sai định dạng.
   → Kỳ vọng: cả hai bị từ chối. Tự chứng minh — chính endpoint này phải báo.
2. PATCH type='wizard'.
   → Kỳ vọng: HTTP 400, body liệt kê đủ mọi giá trị hợp lệ.
3. PATCH body rỗng.
   → Kỳ vọng: no-op, không phải lỗi — UpdatePartnerDto không có field bắt buộc nào.
4. PATCH `_id`, `code`, `status` — **từng cái một** (đều không có trong DTO).
   → Kỳ vọng: mỗi cái bị bỏ qua hoặc từ chối bằng 4xx; **không bao giờ 5xx**, và không bao giờ được ghi.
**Dọn dẹp:** fixture xoá partner.
**Kỳ vọng tổng thể:** mọi update không hợp lệ bị từ chối, và không field định danh hay vòng đời nào ghi được qua PATCH.
**Ghi chú:** FAILED có chủ đích ở bước 4 — **BUG-API-024**, ba lỗi riêng biệt. (a) `_id` trả **HTTP 500** và body lộ nguyên văn lỗi của storage engine: *"Plan executor error during findAndModify :: caused by :: Performing an update on the path '_id' would modify the immutable field '_id'"*. (b) `code` **bị ghi** — mã partner sửa được. (c) `status` **bị ghi**, đưa partner đang PENDING thẳng sang `active` mà không qua `POST /partners/{id}/approve`, tức bỏ qua FSM 3 bước ở PRD §12.1 B3 (SA Review → Legal Countersign → SA Final Approval). Bước 1–3 đều pass. **(c) cần BE xác nhận** — có thể là quyền override cố ý cho SA chứ không phải bypass; (a) và (b) là lỗi trong mọi trường hợp.

### API · PARTNER_USERS

#### PARTNER_API_PARTNER_USERS_001
**Mô tả test:** SA list các portal user của một partner: GET /sa-partners-api/v1/sa/partner-users?partnerId= trả về danh sách user với role.
**Chuẩn bị (điều kiện tiên quyết):** Partner của member test cố định (`run_on`) — không mời user; member là dòng đã biết để tìm.
**Các bước:**
1. GET partner-users lọc theo partnerId (limit=20).
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}.
2. Verify member test cố định xuất hiện với role + status, và list được scope.
   → Expected: user hiện diện với role + status + email; mọi row có partnerId == partner yêu cầu.
3. Verify không lộ field nhạy cảm.
   → Expected: không có key password/token/secret/tempPassword trong bất kỳ row nào (invite mang tempPassword; list thì không được).
**Teardown:** không có gì để xoá (chỉ đọc, trên phiên admin cố định).
**Expected (tổng):** Danh sách user scope-partner với role/status, không lộ credential.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105621). Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED. Đối trọng negative (pagination/filter không hợp lệ) là _011.

#### PARTNER_API_PARTNER_USERS_002
**Mô tả test:** SA mời một partner-portal user: POST /sa-partners-api/v1/sa/partner-users tạo user với một role.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner và QA approver duyệt nó (member chỉ vào được partner active); dựng một payload invite (partnerId + email + firstName + lastName + role='sales').
**Các bước:**
1. Mời portal user.
   → Expected: HTTP 201 (envelope statusCode 200); userId do server cấp.
2. Verify mọi field gửi đi được lưu (không bị đổi ngầm).
   → Expected: partnerId/email/firstName/lastName/role echo đúng như đã gửi.
3. User đang chờ kích hoạt, link đã gửi qua mail, không trả mật khẩu.
   → Expected: status 'pending_activation'; activationEmailSent true; có invitationExpiresAt; không có tempPassword.
4. Verify user truy xuất được trong list của partner.
   → Expected: user xuất hiện trong GET partner-users?partnerId.
**Teardown:** xóa partner cha.
**Expected (tổng):** Invite tạo một partner-portal user với role đã chọn, ở trạng thái chờ cho tới khi kích hoạt từ mail.
**Ghi chú:** PASS 2026-11-30 (TC 2060702, run_20261130_164718). **Đổi flow 2026-11-02 (onboarding KYB/KYC, dev):** tạo partner (pending) → mail thông báo → SA duyệt (active) → chỉ khi đó mới mời member được (mời vào partner pending = 409) → mỗi member ở `pending_activation` và tự kích hoạt bằng link một lần trong mail (72 giờ). Token chỉ có trong hộp mail nên lần đăng nhập đầu của member mới là TEST TAY; setup giờ duyệt partner trước. Model "email sent + user PENDING" của plan chính là cách BE làm hiện nay (tới 2026-10-29 BE còn tạo user ACTIVE + tempPassword). Đối trọng negative (field không hợp lệ) là _012; duplicate (cùng email) là _013.

#### PARTNER_API_PARTNER_USERS_003
**Mô tả test:** SA reset password của một partner-portal user: POST /sa-partners-api/v1/sa/partner-users/{userId}/reset-password cấp một credential mới.
**Chuẩn bị (điều kiện tiên quyết):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. Reset password của user.
   → Expected: HTTP 200; message xác nhận; response tham chiếu cùng userId.
2. Verify một credential mới được cấp.
   → Expected: một tempPassword mới, khác cái của invite.
3. Verify reset lặp lại được (mutating action, không phải one-shot).
   → Expected: một reset thứ hai cũng trả 200.
**Teardown:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Expected (tổng):** Reset cấp một credential hand-off mới và là một mutating action lặp lại được.
**Ghi chú:** PASS 2026-11-30 (TC 2060703, run_20261130_164718). PASSED 2026-11-03 (run_20261103_105621) trên member test cố định. Credential mới được so với mật khẩu tạm mà lần reset của member vừa cấp. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: BLOCKED từ 2026-11-02 — reset cần user ĐÃ KÍCH HOẠT (user đang chờ trả 409 "Use Resend invitation"), mà kích hoạt chỉ qua link trong mail (test tay). Trước đây: PASSED. TC↔BE: plan ghi "reset LINK sent", nhưng BE trả một tempPassword mới (model temp-password) — xác nhận với BE. Idempotency: reset không phải create — lặp lại là hợp lệ, nên không có TC duplicate-create. Đối trọng negative (id không hợp lệ) là _014.

#### PARTNER_API_PARTNER_USERS_011
**Mô tả test:** Đối trọng negative của _001 (list partner-users): pagination/filter không hợp lệ được xử lý với code đúng — case đã validate 4xx, một ghost filter 200-empty, param lỏng default gracefully — không bao giờ 5xx. Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/partner-users với param đang test)
1. page=0 → **400** 'skip must be a non-negative integer'.
2. page=-1 → **400** 'skip must be a non-negative integer'.
3. limit quá max (999999) → **400** 'limit must not exceed 100'.
4. Malformed partnerId ('not-an-id') → **400** 'partnerId must be a mongodb id'.
5. Ghost partnerId (đúng định dạng nhưng không tồn tại, dùng như một FILTER) → **200** với một list rỗng (một filter không khớp gì, không phải 404).
6. Param lỏng (limit=0 / page không phải số / sort không xác định) → **200** (default ngầm), vẫn không bao giờ 5xx.
**Expected (tổng):** Input không hợp lệ đã validate → 4xx; một ghost filter → 200-empty; param lỏng default gracefully; không bao giờ 5xx.
**Ghi chú:** PASSED. Ghi chú WEAK-VALIDATION cần xác nhận với BE: khác với audit-log list (400 các cái này), limit=0 / page không phải số / sort không xác định bị default ngầm (200) thay vì reject. (Ghost partnerId ở đây là một query FILTER → 200-empty là đúng, khác với một ghost PATH id → 404.)

#### PARTNER_API_PARTNER_USERS_012
**Mô tả test:** Đối trọng negative của _002 (invite): tám payload không hợp lệ/thiếu, mỗi cái bị từ chối với 400 + một message mô tả. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner (payload invite baseline hợp lệ, role='admin').
**Các bước:** (mỗi case = một POST /v1/sa/partner-users với field đang test bị hỏng)
1. Thiếu email → **400** 'email must be an email'.
2. Thiếu firstName → **400** message đề cập "firstname".
3. Thiếu lastName → **400** message đề cập "lastname".
4. Thiếu partnerId → **400** 'partnerId must be a mongodb id'.
5. Enum role không hợp lệ ('bogus') → **400** 'role must be one of'.
6. Email không hợp lệ ('not-an-email') → **400** 'email must be an email'.
7. Ghost partnerId (đúng định dạng nhưng không tồn tại, gửi như một BODY FK) → **400** 'Partner … not found'.
8. Malformed partnerId ('not-an-id') → **400** 'mongodb id'.
**Teardown:** xóa partner cha.
**Expected (tổng):** Mọi payload invite không hợp lệ bị từ chối với 400 + một message field/rõ ràng; không tạo user.
**Ghi chú:** PASSED. Case 7 (ghost partnerId) là một foreign-key reference trong BODY, nên 400 được chấp nhận (khác với một ghost PATH id → 404); nó tự chứng minh (endpoint trả "Partner … not found").

#### PARTNER_API_PARTNER_USERS_013
**Mô tả test:** Đối trọng idempotency/duplicate của _002 (invite): mời cùng email hai lần không được tạo một user duplicate.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner + mời một user (email E); cùng payload được dùng lại cho lần re-invite.
**Các bước:**
1. Re-invite CÙNG email E.
   → Expected: một outcome xác định — reject (409) HOẶC idempotent (không user mới).
2. Verify partner KHÔNG kết thúc với một user duplicate-email (list các user của partner).
   → Expected: đúng 1 user cho email E.
**Teardown:** xóa partner cha.
**Expected (tổng):** Re-invite không được tạo một user duplicate-email (email là login identity).
**Ghi chú:** PASSED — verified 2026-07-23. BE đã fix gap duplicate-invite: re-invite cùng email không còn tạo user thứ hai (list hiện đúng 1). Marker `be_gap` đã gỡ 2026-08-10 — TC quay lại trong merge gate, entry Bug_Tracker đã Closed.

#### PARTNER_API_PARTNER_USERS_014
**Mô tả test:** Đối trọng negative của _003 (reset password): id không hợp lệ bị từ chối với code đúng (không bao giờ 5xx). Tự chứng minh; tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một POST /v1/sa/partner-users/{userId}/reset-password)
1. Ghost userId (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → kỳ vọng **404** Not Found, message "not found". **Hiện FAIL** — BE trả 400 ("User 000… not found").
2. Malformed userId ('not-an-id') → **400** Bad Request, message "invalid id".
**Expected (tổng):** userId không tồn tại → 404; malformed userId → 400; không bao giờ 5xx.
**Ghi chú:** FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-016**). Gap (case 1): một userId đúng định dạng nhưng không tồn tại trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 2 đúng. Xác nhận với BE.
#### PARTNER_API_PARTNER_USERS_015
**Mô tả:** SA gỡ khoá tài khoản partner user (POST /sa-partners-api/v1/sa/partner-users/{userId}/unlock), chứng minh bằng hiệu ứng từ đầu đến cuối chứ không bằng status code.
**Setup (tiền điều kiện):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. Login bằng member test với mật khẩu (tạm) hiện tại.
   → Mong đợi: HTTP 200 — nếu không thì hỏng fixture chứ không phải hỏng endpoint.
2. Gửi mật khẩu sai liên tiếp cho tới khi tài khoản bị khoá (tối đa 8 lần).
   → Mong đợi: tài khoản bị khoá; TC ghi lại số lần cần thiết chứ không giả định trước một con số.
3. Thử mật khẩu ĐÚNG trong lúc đang khoá.
   → Mong đợi: bị từ chối — một lockout mà vẫn cho mật khẩu đúng đi qua thì chỉ là hình thức.
4. SA gọi unlock.
   → Mong đợi: HTTP 200, `data.userId` đúng user được hỏi, và có `message`.
5. Login lại bằng mật khẩu đúng.
   → Mong đợi: HTTP 200.
**Teardown:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Mong đợi (tổng thể):** unlock thật sự xoá lockout, chứ không chỉ báo thành công.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105621) trên member test cố định. Nếu một lần chạy lỗi để lại khoá, lần reset của test kế tiếp sẽ mở. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED, khoá ở lần sai thứ 4 (cửa sổ 30 phút). Status code không chứng minh được gì trên endpoint này — đo 2026-09-24, unlock trả 200 kể cả với user không hề bị khoá — và đó chính là lý do bước 5 tồn tại. Ngưỡng được ĐO lúc chạy chứ không ghim cứng: nó chưa có trong §9.1 lẫn §5.1 (đã nêu ở OQ-28), nên hard-code số 4 sẽ biến một thay đổi chính sách hợp lệ thành test đỏ, còn viết như hiện tại thì TC chỉ đỏ khi tài khoản không còn bị khoá nữa.

#### PARTNER_API_PARTNER_USERS_016
**Mô tả:** Cặp negative của _015: user id không tồn tại, id không phải id, và trường hợp gọi lặp.
**Setup (tiền điều kiện):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. Unlock một user id đúng định dạng nhưng không tồn tại.
   → Mong đợi: 4xx nêu rõ user nào — thành công im lặng trên một id không thể tồn tại sẽ giấu lỗi gõ nhầm của SA.
2. Unlock 'not-an-id'.
   → Mong đợi: HTTP 400.
3. Unlock một user KHÔNG bị khoá, hai lần liên tiếp, rồi login bằng user đó.
   → Mong đợi: cả hai lần trả cùng một code (đo được: 200), và sau đó user vẫn login được.
**Teardown:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Mong đợi (tổng thể):** target không hợp lệ bị từ chối, và unlock thừa thì vô hại.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105621) trên member test cố định. Nếu một lần chạy lỗi để lại khoá, lần reset của test kế tiếp sẽ mở. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED. Unlock là HÀNH ĐỘNG thay đổi trạng thái chứ không phải create, nên công thức 409-hoặc-idempotent của rule 8 không áp dụng máy móc — câu hỏi thật là BE muốn gì khi không có gì để xoá, và câu trả lời đo được là 200 no-op. Bước 3 assert điều đó, cộng thêm tính chất quan trọng hơn cả status code: sau hai lần unlock thừa, tài khoản vẫn dùng được — unlock no-op không làm hỏng một tài khoản vốn không cần sửa gì.

#### PARTNER_API_PARTNER_USERS_017
**Mô tả:** Khoá thì phải khoá thật. Trước đợt auth hardening v26, một user bị thu hồi vẫn dùng được cho tới khi access token hết hạn, nên khoá một người vẫn để họ truy cập commission và tài khoản ngân hàng thêm tới 15 phút. Giờ **request kế tiếp** phải chết. TC đi hết vòng đời trên bề mặt SA: disable (kèm `reason` bắt buộc, có audit) → session đang sống bị từ chối → enable → user active trở lại nhưng **không** được đăng nhập lại hộ, token chết vẫn chết, chỉ login mới dùng được.
**Setup (tiền đề):** Một member test cố định (config `test_members`, partner `run_on`), được SA reset trước (enable → unlock → reset mật khẩu, trả về mật khẩu tạm) rồi đăng nhập — không mời user.
**Các bước:**
1. Setup: một member test cố định, đã đăng nhập.
   → Kỳ vọng: phiên portal hoạt động trước khi khoá bất cứ thứ gì.
2. Disable kèm `reason` bắt buộc → 200 + status suspended.
   → Kỳ vọng: HTTP 200 và user đọc ra `status: "suspended"`.
3. Session đang sống bị từ chối ngay ở **request kế tiếp**.
   → Kỳ vọng: token đã cấp trả **401** — ngay lập tức, không phải đợi token hết hạn.
4. Enable → 200 + user active trở lại.
   → Kỳ vọng: HTTP 200 và status không còn là `suspended`.
5. Enable **không** đăng nhập lại hộ user.
   → Kỳ vọng: token bị giết lúc disable vẫn 401, trong khi một lần login mới của org vẫn thành công — enable khôi phục **tài khoản**, không khôi phục **phiên**.
**Teardown:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Kỳ vọng tổng:** Lệnh disable của SA khoá tức thì; lệnh enable tương ứng chỉ khôi phục tài khoản.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105621) trên member test cố định. Member không phải admin, nên disable nó không bao giờ làm org mất admin; lần đăng nhập mới sau khi enable là của chính member. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED (2026-10-16). Đo được: `status` chuyển thành `suspended`, phiên đang sống trả 401 "Partner session is no longer valid", và sau khi enable thì token cũ vẫn chết.

#### PARTNER_API_PARTNER_USERS_018
**Mô tả:** Negative đối ứng của _017. `reason` có audit chính là **lý do tồn tại** của route này — một lệnh khoá không có giải trình thì không audit được — nên mọi cách bỏ sót nó đều phải bị từ chối. Nhóm ca về id mang thêm một tính chất: id ma và id sai định dạng phải bị từ chối **giống hệt nhau**, nếu không route thành công cụ dò xem user id nào có thật. Chạy hết các case và gom lỗi.
**Setup (tiền đề):** Một partner active có một user được mời (`status: pending_activation`, được assert ở bước 1).
**Các bước:**
1. Setup: partner active + một user đã mời.
   → Kỳ vọng: lời mời trả về userId với status `invited`.
2. Disable không có `reason` dùng được thì bị từ chối.
   → Kỳ vọng: thiếu `reason`, `reason` rỗng, và `reason` dài quá 2.000 ký tự đều trả 400.
3. Id ma và id sai định dạng bị từ chối giống hệt nhau.
   → Kỳ vọng: cả hai trả **cùng** một mã 4xx (đo được: 404), không 200 và không 5xx.
4. User `invited` không thể bị "enable" thành có thật.
   → Kỳ vọng: enable một user chưa từng chấp nhận lời mời trả **409** (tài liệu BE §1.4).
**Teardown:** Xoá partner.
**Kỳ vọng tổng:** Mọi lần disable/enable không hợp lệ đều bị từ chối với đúng mã.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_105621). BUG-API-052 đã CLOSE — KHÔNG PHẢI BUG: log trên tiền đề sai (trước 2026-10-29 invite tạo user ACTIVE, nên enable trả 200 là đúng). Từ luồng kích hoạt qua link, user được mời là `pending_activation` và enable trả 409 đúng tài liệu. Bước 1 giờ assert trạng thái đó. Đã gỡ marker `be_gap`. Trước đó: Bước 2 và 3 **PASS** đúng như tài liệu (400 cho mọi `reason` không dùng được; 404 đồng nhất cho cả hai id sai). Bước 4 phát hiện **enable một user `invited` trả 200 chứ không phải 409 như tài liệu** — một lời mời chưa ai chấp nhận bị lật thành active, nên một người chưa hoàn tất onboarding vẫn được tính là thành viên đã kích hoạt. Đã ghi thành **BUG-API-052** (Major / P2) ngày 2026-10-20, đo lại vẫn nguyên trong run_20261020_144710.

### API · TERRITORIES

#### PARTNER_API_TERRITORIES_001
**Mô tả test:** SA gán một territory cho một partner: POST /sa-partners-api/v1/sa/territories lưu nó với effective date.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner; dựng một payload territory (partnerId + label + countries=[US,CA] + exclusivityType='preferred' + effective date).
**Các bước:**
1. Gán territory.
   → Expected: HTTP 201 (envelope statusCode 200/201); id do server cấp; message xác nhận.
2. Verify mọi field gửi đi được lưu (kể cả effective date).
   → Expected: partnerId/label/countries/exclusivityType echo; exclusivityStartDate/EndDate được giữ.
3. Verify truy xuất được qua GET by id.
   → Expected: trả về đúng territory.
**Teardown:** xóa territory + partner cha.
**Expected (tổng):** Gán territory được lưu với field + effective date, truy xuất được theo id.
**Ghi chú:** PASSED. exclusivityType ∈ exclusive/preferred/open; countries là ISO 3166-1 alpha-2. Đối trọng negative (field không hợp lệ) là _011; exclusive-conflict là _012.

#### PARTNER_API_TERRITORIES_002
**Mô tả test:** SA list territory với filter: GET /sa-partners-api/v1/sa/territories (paginated, scoped, filterable).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner + gán một territory (countries=[US], exclusivityType='preferred').
**Các bước:**
1. GET territory lọc theo partnerId (limit=20).
   → Expected: HTTP 200; envelope {statusCode, data[], total} (list này không có field message).
2. Verify territory đã gán xuất hiện, scoped, với schema.
   → Expected: hiện diện với label/countries/exclusivityType; mọi row có partnerId == partner yêu cầu.
3. Lọc theo exclusivityType=preferred.
   → Expected: chỉ trả về row 'preferred'.
**Teardown:** xóa territory + partner cha.
**Expected (tổng):** Danh sách territory scope-partner, well-formed và filterable.
**Ghi chú:** PASSED. Envelope territory list không có field `message` (khác các list khác). Đối trọng negative (filter/pagination không hợp lệ) là _013.

#### PARTNER_API_TERRITORIES_003
**Mô tả test:** SA lấy một territory đơn theo id: GET /sa-partners-api/v1/sa/territories/{id}.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner + gán một territory (countries=[US]); lấy id.
**Các bước:**
1. GET territory theo id.
   → Expected: HTTP 200; id khớp; có partnerId/label/countries/exclusivityType.
**Teardown:** xóa territory + partner cha.
**Expected (tổng):** Get-by-id trả về full territory.
**Ghi chú:** PASSED. Đối trọng negative (id không hợp lệ) là _014.

#### PARTNER_API_TERRITORIES_004
**Mô tả test:** SA gỡ một territory assignment: DELETE /sa-partners-api/v1/sa/territories/{id}.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner + gán một territory (countries=[US]); lấy id.
**Các bước:**
1. Xóa territory.
   → Expected: HTTP 200/204 (delete thành công).
2. Verify territory không còn truy xuất được (GET by id).
   → Expected: GET trả 4xx not-found.
**Teardown:** xóa partner cha.
**Expected (tổng):** Delete gỡ territory; không còn truy xuất được.
**Ghi chú:** PASSED. Đối trọng negative (không hợp lệ/đã-gỡ) là _015.

#### PARTNER_API_TERRITORIES_011
**Mô tả test:** Đối trọng negative của _001 (assign): tám payload không hợp lệ/thiếu, mỗi cái bị từ chối với 400 + một message mô tả. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner (payload territory baseline hợp lệ).
**Các bước:** (mỗi case = một POST /v1/sa/territories với field đang test bị hỏng)
1. Thiếu partnerId → **400** 'partnerId must be a mongodb id'.
2. Thiếu label → **400** message đề cập "label".
3. Thiếu countries → **400** message đề cập "countries".
4. exclusivityType không hợp lệ ('bogus') → **400** 'exclusivityType must be one of'.
5. Country code không hợp lệ ('ZZ') → **400** message đề cập "iso31661".
6. Start date sai ('31-12-2026') → **400** 'iso 8601'.
7. Ghost partnerId (đúng định dạng nhưng không tồn tại, gửi như một BODY FK) → **400** 'Partner … not found'.
8. Malformed partnerId ('not-an-id') → **400** 'mongodb id'.
**Teardown:** xóa partner cha.
**Expected (tổng):** Mọi assign không hợp lệ bị từ chối với 400 + một message field/rõ ràng; không tạo territory.
**Ghi chú:** PASSED. Case 7 (ghost partnerId) là một foreign-key reference trong BODY, nên 400 được chấp nhận (khác với một ghost PATH id → 404); tự chứng minh.

#### PARTNER_API_TERRITORIES_012
**Mô tả test:** Conflict territory exclusive (đối trọng duplicate/conflict của _001): một partner thứ 2 không thể lấy một country đã được giữ exclusive.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo hai partner (p1, p2); chọn một country code ít gặp (IS) để giảm collision.
**Các bước:**
1. Partner 1 lấy một territory EXCLUSIVE trên country.
   → Expected: HTTP 201, territory được tạo (country còn trống).
2. Partner 2 gán một territory EXCLUSIVE trên CÙNG country.
   → Expected: 4xx; message chứa "exclusive" + "conflict".
3. Verify không có territory nào được tạo cho partner 2 (soi response bị từ chối).
   → Expected: không có territory id trong body.
**Teardown:** xóa territory + cả hai partner.
**Expected (tổng):** Overlap exclusive cross-partner bị từ chối; overlap same-partner được cho phép theo thiết kế.
**Ghi chú:** PASSED. BE enforce conflict exclusive cross-partner.

#### PARTNER_API_TERRITORIES_013
**Mô tả test:** Đối trọng negative của _002 (list): năm input filter/pagination không hợp lệ, mỗi cái bị từ chối với 400 + một message rõ ràng (endpoint này validate chặt — không default lỏng; không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/territories với một query không hợp lệ)
1. exclusivityType sai ('bogus') → **400** 'exclusivityType must be one of'.
2. Country sai ('ZZ') → **400** message đề cập "iso31661".
3. limit quá max (999999) → **400** 'must not exceed'.
4. page=0 → **400** 'non-negative'.
5. Malformed partnerId ('not-an-id') → **400** 'mongodb id'.
**Expected (tổng):** Mọi filter/pagination không hợp lệ bị từ chối với 400; không bao giờ 5xx.
**Ghi chú:** PASSED. Endpoint này validate chặt (không default lỏng, khác partner-users list _011).

#### PARTNER_API_TERRITORIES_014
**Mô tả test:** Đối trọng negative của _003 (get by id): id không hợp lệ bị từ chối với code đúng (không bao giờ 5xx). Tự chứng minh; tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/territories/{id})
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → kỳ vọng **404** Not Found, message "not found". **Hiện FAIL** — BE trả 400 ("Territory 000… not found").
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
**Expected (tổng):** Id không tồn tại → 404; malformed id → 400; không bao giờ 5xx.
**Ghi chú:** FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-017**). Gap (case 1): một id đúng định dạng nhưng không tồn tại trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 2 đúng. Xác nhận với BE.

#### PARTNER_API_TERRITORIES_015
**Mô tả test:** Đối trọng negative của _004 (delete): không hợp lệ/đã-gỡ bị từ chối với code đúng. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner + gán một territory (target cho case đã-gỡ).
**Các bước:** (mỗi case = một DELETE /v1/sa/territories/{id})
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → kỳ vọng **404** Not Found, message "not found". **Hiện FAIL** — BE trả 400.
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Territory đã-gỡ (xóa nó, rồi xóa lại) → kỳ vọng **404** Not Found (target không còn tồn tại). **Hiện FAIL** — BE trả 400 ("Territory … not found").
**Teardown:** xóa partner cha.
**Expected (tổng):** Target không tồn tại / đã-gỡ → 404; malformed id → 400. (Đã-gỡ ghi lại hành vi lặp của delete; mutating action, không phải duplicate-create.)
**Ghi chú:** FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-018**). Gap (case 1 & 3): một target not-found trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 2 (malformed) đúng. Xác nhận với BE.
#### PARTNER_API_TERRITORIES_005
**Mô tả:** Idempotency của assign (rule 8): POST cùng territory (cùng partner + label + countries) 2 lần phải trả 409 hoặc trả lại bản ghi đầu — không được tạo bản trùng.
**Setup (điều kiện):** Một partner tạm; một payload `make_territory` (preferred, IS).
**Các bước:**
1. POST territory.
   → Kỳ vọng: 201.
2. POST lại đúng payload đó.
   → Kỳ vọng: 409, hoặc 2xx với `_id` của bản đầu.
3. Liệt kê territory của partner.
   → Kỳ vọng: label chỉ có 1 lần.
**Kỳ vọng tổng:** gán lặp lại không tạo bản trùng.
**Ghi chú:** FAILED 2026-11-04 (TC 2060405, **BUG-API-061**): lần POST thứ hai trả 201 với `_id` mới — 2 bản ghi giống hệt nhau. Confirm with BE.
#### PARTNER_API_TERRITORIES_006
**Mô tả:** PREFERRED không độc quyền: 2 partner cùng giữ một quốc gia dạng Preferred được (PRD §5.4 "Preferred: multiple partners may operate in this space"). Bản positive của _012.
**Setup (điều kiện):** 2 partner tạm; một quốc gia chưa ai giữ Exclusive.
**Các bước:**
1. Gán quốc gia đó dạng preferred cho partner 1, rồi partner 2.
   → Kỳ vọng: cả hai 201.
2. `GET /sa/territories?country=<c>&exclusivityType=preferred`.
   → Kỳ vọng: có cả 2 partner.
**Kỳ vọng tổng:** territory Preferred dùng chung được.
**Ghi chú:** PASSED 2026-11-04 (TC 2060406).
#### PARTNER_API_TERRITORIES_007
**Mô tả:** Exclusive tính theo cặp quốc gia + vertical (PRD §5.4 "region/vertical combination", ví dụ "Exclusive (HR vertical)"): partner 2 bị từ chối cùng quốc gia + cùng vertical, nhưng lấy được với vertical khác.
**Setup (điều kiện):** 2 partner tạm; partner 1 giữ Exclusive một quốc gia trống cho `hr`.
**Các bước:**
1. Partner 2: exclusive, cùng quốc gia, `hr`.
   → Kỳ vọng: 400 "Exclusive territory conflict".
2. Partner 2: exclusive, cùng quốc gia, `payroll`.
   → Kỳ vọng: 201.
**Kỳ vọng tổng:** exclusive giới hạn theo vertical.
**Ghi chú:** FAILED 2026-11-04 (TC 2060407, **BUG-API-062**): bước 2 trả 400 "Exclusive territory conflict" — BE tính exclusive theo quốc gia, bỏ qua vertical. Confirm with BE cách hiểu nào là đúng.
#### PARTNER_API_TERRITORIES_008
**Mô tả:** Territory Exclusive đã hết hạn không còn chặn quốc gia: partner 1 giữ Exclusive 2025-01-01 → 2025-06-30; partner 2 giờ lấy Exclusive được (data model `effectiveFrom / effectiveTo`).
**Setup (điều kiện):** 2 partner tạm; Exclusive đã hết hạn của partner 1 trên một quốc gia trống.
**Các bước:**
1. Partner 2: exclusive trên cùng quốc gia, không ghi ngày.
   → Kỳ vọng: 201.
**Kỳ vọng tổng:** exclusive hết hiệu lực khi hết khoảng ngày.
**Ghi chú:** FAILED 2026-11-04 (TC 2060408, **BUG-API-063**): 400 "Exclusive territory conflict" — BE không xét ngày kết thúc. Confirm with BE.
#### PARTNER_API_TERRITORIES_009
**Mô tả:** `GET /partner/portal/territories` chỉ trả territory của chính partner đang gọi.
**Setup (điều kiện):** Partner Referral cố định (`referral_portal`) và một partner tạm, mỗi bên có một territory preferred trên IS (xoá sau khi chạy).
**Các bước:**
1. Partner Referral liệt kê territory của mình.
   → Kỳ vọng: có label của mình; không có label của partner kia; mọi `partnerId` là của mình.
**Kỳ vọng tổng:** territory được cô lập theo partner trên portal.
**Ghi chú:** PASSED 2026-11-04 (TC 2060409).
#### PARTNER_API_TERRITORIES_010
**Mô tả:** Gán và xoá territory được ghi audit (PRD §12): dòng `partner.territory.assigned` / `partner.territory.removed`, category `SA_AUDIT_PARTNER`, resource `partner_territory` <id>, actor = user SA.
**Setup (điều kiện):** Một partner tạm.
**Các bước:**
1. Gán một territory rồi xoá.
   → Kỳ vọng: 201, rồi 2xx.
2. `GET /sa/audit-logs?search=<label>` (poll ≤ 60 s) tìm `partner.territory.assigned`.
   → Kỳ vọng: ≥ 1 dòng; category SA_AUDIT_PARTNER; resource.type partner_territory, resource.id = territory; actor = user SA; `after.countries` ["IS"].
3. Tương tự cho `partner.territory.removed`.
   → Kỳ vọng: ≥ 1 dòng, cùng category / resource / actor.
**Kỳ vọng tổng:** thay đổi territory truy vết được.
**Ghi chú:** PASSED 2026-11-04 (TC 2060410). Quan sát thêm (không assert): mỗi hành động được ghi HAI lần — 2 dòng cùng `correlationId`, một dòng có `actor.userId` + `eventId`, một dòng có `actor.saUserId`.
#### PARTNER_API_TERRITORIES_016
**Mô tả:** Territory Exclusive được áp khi đăng ký deal (PRD §5.4: "Exclusive: only this partner may register deals in this region/vertical combination. Conflicts auto-routed to this partner"): partner KHÁC đăng ký deal cho khách ở quốc gia đó thì bị từ chối hoặc bị đánh dấu conflict.
**Setup (điều kiện):** Một partner tạm giữ Exclusive một quốc gia trống; partner Referral cố định (`referral_portal`) và plan đầu tiên portal của nó đưa ra.
**Các bước:**
1. Partner Referral đăng ký deal với `prospectCountry` = quốc gia đó.
   → Kỳ vọng: bị từ chối (4xx), hoặc `conflictStatus` ≠ `none`.
**Teardown:** deal tạo ra bị reject (QA approver); territory và partner bị xoá.
**Kỳ vọng tổng:** territory Exclusive bảo vệ thị trường của partner giữ nó.
**Ghi chú:** FAILED 2026-11-04 (TC 2060416, **BUG-API-064**): 201 "Deal registered", `conflictStatus` none — rule territory chưa áp vào deal; OpenAPI phần deal không nhắc territory. Confirm with BE.
#### PARTNER_API_TERRITORIES_017
**Mô tả:** Negative của _001 cho ngày hiệu lực: `exclusivityEndDate` trước `exclusivityStartDate` phải bị từ chối 400, không lưu gì.
**Setup (điều kiện):** Một partner tạm.
**Các bước:**
1. POST với start 2026-12-01, end 2026-01-01.
   → Kỳ vọng: 400.
**Kỳ vọng tổng:** khoảng ngày ngược bị từ chối.
**Ghi chú:** FAILED 2026-11-04 (TC 2060417, **BUG-API-065**): 201 "Territory assigned successfully". Bản UI: PARTNER_UI_SA_PARTNER_MODULE_025. Confirm with BE.
### API · CERTIFICATIONS_SA

#### PARTNER_API_CERTIFICATIONS_SA_001
**ĐÃ PHỦ (2026-11-17) bởi PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010 — không viết TC riêng.**
**Ghi chú (CROSS-REF):** Grant một certification đã được cover bởi PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010 (certification earned: granted + listed + event + re-evaluate tier), với _020 (grant input không hợp lệ) và _022 (re-grant idempotency, fail-by-design). Không re-implement ở đây để tránh một test duplicate. Nếu cần một CERTIFICATIONS_SA_001 standalone, trỏ nó vào cùng endpoint POST /v1/sa/partner-users/{userId}/certifications.

#### PARTNER_API_CERTIFICATIONS_SA_002
**Mô tả test:** SA revoke một partner certification: DELETE /sa-partners-api/v1/sa/partner-users/{userId}/certifications/{type} (body reason) soft-revoke nó.
**Chuẩn bị (điều kiện tiên quyết):** Member Sales cố định của `run_on` (không mời user); cert sales_certified còn active từ lần chạy trước bị thu hồi trước; sau đó là các bước dưới đây.
**Các bước:**
1. Revoke certification (với một reason).
   → Expected: HTTP 200; message xác nhận; status='revoked'.
2. Verify cert hiện là revoked trong cert list của partner (soft-revoke).
   → Expected: record cert vẫn còn với status='revoked' (không bị hard-remove).
**Teardown:** không có gì để xoá — member giữ các bản ghi cert (đã thu hồi); lần chạy sau thu hồi cert còn active trước.
**Expected (tổng):** Revoke soft-remove cert (status='revoked'), giữ trong list.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_131129) trên member test cố định — partner và member dùng chung, nên các bước kiểm danh sách chỉ xét cert của chính member (user khác cũng có cùng loại, và các lần chạy trước để lại bản ghi đã thu hồi). Trước đó mỗi lần chạy mời một user mới. Trước đó: PASSED. TC↔BE: plan ghi "certification removed", BE soft-revoke (status='revoked', giữ record) — xác nhận BE. Đối trọng negative (input/state không hợp lệ) là _012.

#### PARTNER_API_CERTIFICATIONS_SA_003
**Mô tả test:** SA list certification của một partner team: GET /sa-partners-api/v1/sa/partners/{partnerId}/certifications.
**Chuẩn bị (điều kiện tiên quyết):** Member Sales cố định của `run_on` (không mời user); cert sales_certified còn active từ lần chạy trước bị thu hồi trước; sau đó là các bước dưới đây.
**Các bước:**
1. GET certification của partner (limit=20).
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}.
2. Verify cert đã grant xuất hiện với schema, scope theo partner.
   → Expected: cert hiện diện với certificationType/status/userId/earnedAt/expiresAt; mọi row có partnerId == partner yêu cầu.
3. Lọc theo status=active.
   → Expected: chỉ trả về active cert.
**Teardown:** không có gì để xoá — member giữ các bản ghi cert (đã thu hồi); lần chạy sau thu hồi cert còn active trước.
**Expected (tổng):** Danh sách cert scope-partner, well-formed và filterable.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_131129) trên member test cố định — partner và member dùng chung, nên các bước kiểm danh sách chỉ xét cert của chính member (user khác cũng có cùng loại, và các lần chạy trước để lại bản ghi đã thu hồi). Trước đó mỗi lần chạy mời một user mới. Trước đó: PASSED. Filter: status ∈ active/expired/revoked; enum certificationType; expiringWithinDays. Đối trọng negative (filter/pagination không hợp lệ) là _013.

#### PARTNER_API_CERTIFICATIONS_SA_004
**Mô tả test:** SA list certification sắp hết hạn: GET /sa-partners-api/v1/sa/certifications?expiringWithinDays=N.
**Các bước:**
1. GET /sa/certifications?expiringWithinDays=30.
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; mọi cert trả về hết hạn trong 30 ngày (một kết quả rỗng chấp nhận được — WARN-skip).
2. Boundary max của expiringWithinDays (365) được chấp nhận.
   → Expected: HTTP 200.
**Expected (tổng):** Danh sách cert sắp hết hạn trả về một envelope well-formed; cửa sổ expiringWithinDays giới hạn 1..365.
**Ghi chú:** PASSED. Xác nhận BE: list SA-wide trả total=0 ngay cả khi có active cert (thấy được qua per-partner list _003) — có thể khác biệt scoping/index; ngữ nghĩa filter được assert trên bất kỳ cái gì trả về, case rỗng WARN-skip. Đối trọng negative (filter/pagination không hợp lệ) là _014.

#### PARTNER_API_CERTIFICATIONS_SA_012
**Mô tả test:** Đối trọng negative của _002 (revoke): năm case input/state không hợp lệ, mỗi cái bị từ chối với code riêng + một message rõ ràng. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** Member Sales cố định của `run_on` (không mời user); cert sales_certified còn active từ lần chạy trước bị thu hồi trước; sau đó là các bước dưới đây.
**Các bước:** (mỗi case = một DELETE /v1/sa/partner-users/{userId}/certifications/{type})
1. Thiếu reason → **400** 'reason should not be empty'.
2. Cert không có ('hr_specialist', user hợp lệ không có nó) → kỳ vọng **404** Not Found ('Active … not found'). **Hiện FAIL** — BE trả 400.
3. Ghost userId (đúng định dạng nhưng không tồn tại) → kỳ vọng **404** Not Found ('User … not found'). **Hiện FAIL** — BE trả 400.
4. Malformed userId ('not-an-id') → **400** 'invalid id'.
5. Cert đã-revoke (revoke, rồi revoke lại) → kỳ vọng **404** Not Found (không có active cert). **Hiện FAIL** — BE trả 400.
**Teardown:** không có gì để xoá — member giữ các bản ghi cert (đã thu hồi); lần chạy sau thu hồi cert còn active trước.
**Expected (tổng):** Thiếu reason / malformed id → 400; mọi target not-found → 404. Không bao giờ 5xx.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_131129) trên member test cố định — partner và member dùng chung, nên các bước kiểm danh sách chỉ xét cert của chính member (user khác cũng có cùng loại, và các lần chạy trước để lại bản ghi đã thu hồi). Trước đó mỗi lần chạy mời một user mới. Trước đó: FAILED (by design / `be_gap`, loại khỏi merge gate; tracked trong Bug_Tracker **BUG-API-019**). Gap (case 2, 3, 5): một target not-found trả **400** ("not found") thay vì **404** — cùng root cause với gap get-by-id của deals. Case 1 & 4 đúng. Xác nhận với BE.

#### PARTNER_API_CERTIFICATIONS_SA_013
**Mô tả test:** Đối trọng negative của _003 (list cert theo partner): filter/pagination không hợp lệ được xử lý với code đúng — case đã validate 4xx, một ghost partner scope 200-empty — không bao giờ 5xx. Tất cả case đều chạy (thu thập failure).
**Chuẩn bị (điều kiện tiên quyết):** SA tạo một partner (baseline).
**Các bước:** (mỗi case = một GET /v1/sa/partners/{partnerId}/certifications với param đang test)
1. Enum status sai ('bogus') → **400** 'status must be one of'.
2. Enum certificationType sai ('bogus') → **400** 'certificationType must be one of'.
3. limit quá max (999999) → **400** 'must not exceed 100'.
4. Malformed partnerId ('not-an-id') → **400** 'invalid id'.
5. Ghost partnerId (đúng định dạng nhưng không tồn tại, dùng như SCOPE của list) → **200** với một list rỗng (một scope không khớp gì, không phải 404).
6. page=0 → **400** 'non-negative' (bị từ chối; không bao giờ 5xx).
**Expected (tổng):** Filter/pagination không hợp lệ đã validate → 4xx; một ghost partner scope → 200-empty; không bao giờ 5xx.
**Ghi chú:** PASSED. Ghost partnerId ở đây là SCOPE của list → 200-empty được chấp nhận (khác với một ghost PATH id trong get/revoke → 404). page=0 bị từ chối (400), không lỏng.

#### PARTNER_API_CERTIFICATIONS_SA_014
**Mô tả test:** Đối trọng negative của _004 (SA cert list): bảy input filter/pagination không hợp lệ, mỗi cái bị từ chối với 400 + một message rõ ràng (không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/certifications với một query không hợp lệ)
1. Enum status sai ('bogus') → **400** 'status must be one of'.
2. Enum certificationType sai ('bogus') → **400** 'certificationType must be one of'.
3. expiringWithinDays = 0 → **400** 'must not be less than 1'.
4. expiringWithinDays âm → **400** 'must not be less than 1'.
5. expiringWithinDays > 365 (366) → **400** 'must not be greater than 365'.
6. limit quá max (999999) → **400** 'limit must not exceed 100'.
7. page=0 → **400** 'non-negative'.
**Expected (tổng):** Mọi filter/pagination không hợp lệ bị từ chối với 400; không bao giờ 5xx. expiringWithinDays giới hạn 1..365.
**Ghi chú:** PASSED.
### API · PARTNER_TEAM

PRD §4.10 "Partner Team Management + Referral Links" — partner org quản lý **thành viên của
chính mình**. KHÔNG phải "Partner Directory" phía SA (§5.1, nơi SA operator duyệt danh sách
**tổ chức partner**); cái đó là `PARTNER_UI_SA_PARTNER_MODULE_*`. Path của BE ghi `directory`
nhưng feature là danh sách team của chính org này.

Đổi tên từ `TEAM_REFERRAL_LINKS` ngày 2026-09-16: §4.10 là một feature gồm hai nửa, nửa team
đã deploy còn nửa referral thì chưa, và tên cũ chỉ phủ đúng cái nửa **không tồn tại**. Cùng tên
với `UI · PARTNER_TEAM` là có chủ đích — một feature, hai tầng.

#### PARTNER_API_PARTNER_TEAM_001
**Mô tả:** Partner admin mời thành viên rồi đọc danh sách team: POST /sa-partners-api/v1/partner/directory/users, sau đó GET list và GET theo id trả về cùng một record, giới hạn trong partnerId của người gọi.
**Điều kiện tiên quyết:** Phiên portal của admin Referral cố định (`referral_portal`). Member được mời thật (mời từ portal, tính vào hạn mức riêng của admin) và lời mời bị huỷ khi dọn dẹp.
**Các bước:**
1. Mời thành viên với đủ field của DTO (email, firstName, lastName, role='sales').
   → Kỳ vọng: HTTP 201; body có userId + email + role.
2. Kiểm mọi field gửi lên được echo nguyên vẹn.
   → Kỳ vọng: email/firstName/lastName/role giống hệt lúc gửi; partnerId == partner của session; role nằm trong enum (admin|sales|finance|viewer); status là chuỗi không rỗng.
3. Lấy danh sách team (limit=50).
   → Kỳ vọng: HTTP 200; envelope {statusCode, data[], total, message}; total là int ≥ 2 (session user + thành viên vừa mời); thành viên có mặt kèm _id/email/role/status/firstName/lastName.
4. Kiểm scoping partner trên danh sách.
   → Kỳ vọng: partnerId của mọi dòng == partner của session.
5. Kiểm không lộ thông tin đăng nhập trong danh sách.
   → Kỳ vọng: không có key password/token/secret/credential/tempPassword ở dòng nào (response **invite** có tempPassword là đúng thiết kế; danh sách thì không được).
6. Đọc lại session user theo id.
   → Kỳ vọng: HTTP 200 và data.userId == đúng id đã hỏi.
**Dọn dẹp:** huỷ lời mời (SA cancel-invitation); tài khoản cố định giữ nguyên.
**Kỳ vọng tổng thể:** partner admin mời được thành viên và đọc lại được, giới hạn trong partner của mình, không lộ credential.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: FAILED có chủ đích ở bước 6 — **BUG-API-022**. `GET /v1/partner/directory/users/{userId}` **bỏ qua path param**: hỏi session user lại trả về thành viên vừa mời, còn id ma (`000000000000000000000000`) hay id sai định dạng (`not-an-id`) đều trả HTTP 200 với đúng record đó. Scoping partner vẫn đúng — partner thứ hai hỏi thành viên của partner này sẽ nhận **user của chính nó**, không bao giờ nhận record này — nên đây là **sai dữ liệu**, không phải rò chéo partner (§9.1 còn nguyên). Bước 1–5 đều pass. Cần xác nhận với BE.

#### PARTNER_API_PARTNER_TEAM_002
**Mô tả:** Bản negative của _001: payload mời không hợp lệ và id thành viên không hợp lệ trên /sa-partners-api/v1/partner/directory/users.
**Điều kiện tiên quyết:** Phiên portal của admin Referral cố định (`referral_portal`).
**Các bước:**
1. Mời thiếu `email`.
   → Kỳ vọng: HTTP 400 (DirectoryInvitePartnerUserDto bắt buộc).
2. Mời thiếu `firstName`.
   → Kỳ vọng: HTTP 400.
3. Mời thiếu `lastName`.
   → Kỳ vọng: HTTP 400.
4. Mời với role='wizard' (ngoài enum).
   → Kỳ vọng: HTTP 400 kèm danh sách giá trị hợp lệ.
5. Mời với email='not-an-email'.
   → Kỳ vọng: HTTP 400 "email must be an email".
6. GET userId ma (ObjectId đúng định dạng nhưng không tồn tại).
   → Kỳ vọng: HTTP 404 not-found. Tự chứng minh — chính endpoint đang test phải báo, nên không cần GET ở service nguồn.
7. GET userId sai định dạng ('not-an-id').
   → Kỳ vọng: HTTP 400 invalid-id.
**Dọn dẹp:** không có gì để xoá (chỉ đọc, trên phiên admin cố định).
**Kỳ vọng tổng thể:** mọi input sai đều bị từ chối bằng 4xx nêu rõ vấn đề; không bao giờ 5xx.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: FAILED có chủ đích ở bước 6–7 — **BUG-API-022**, cùng nguyên nhân gốc với bước 6 của _001: cả hai id đều trả HTTP 200 kèm record thật. Bước 1–5 đều pass, tức BE validate DTO đúng; chỉ phần tra cứu theo id là hỏng. Tất cả case chạy trong một lượt (gom lỗi). Email trùng **cố ý không** nằm ở đây — nó là _008 (rule 8). Cần xác nhận với BE.

#### PARTNER_API_PARTNER_TEAM_003
**Mô tả:** Hai rollup theo từng thành viên: GET /sa-partners-api/v1/partner/directory/users/{userId}/deals và /commissions, cả hai đều bắt buộc query `partnerId`. Kiểm envelope, deal vừa đăng ký có xuất hiện không, rollup có **phân biệt** giữa các thành viên không, và partner khác có đọc được các dòng này bằng cách truyền partnerId của partner này không.
**Điều kiện tiên quyết:** Phiên portal của admin Referral cố định (`referral_portal`); member VIEWER cố định của cùng partner (viewer không đăng ký deal được nên không có deal nào); một deal do admin đăng ký; admin Channel cố định (`channel_portal`) làm partner thứ hai.
**Các bước:**
1. GET deals của session user.
   → Kỳ vọng: HTTP 200; envelope {statusCode, data[], total, message}; total là int; deal vừa đăng ký có mặt.
2. Kiểm dòng deal đúng cấu trúc và đúng partner.
   → Kỳ vọng: có _id/partnerId/dealType/status/prospectName; partnerId == partner của session; status thuộc enum (registered|approved|in_progress|won|lost|expired|rejected); không có key password/token/secret/credential/tempPassword.
3. GET commissions của thành viên.
   → Kỳ vọng: HTTP 200; data[] là list; total là int. Ledger **rỗng vẫn hợp lệ** — commission chỉ sinh ra sau khi deal WON.
4. Partner **thứ hai** hỏi deals của **chính member này**.
   → Kỳ vọng: partner kia **không thấy** deal nào của partner này — hoặc 404 (thành viên không thuộc org của người gọi; là câu BE trả từ 2026-10-20, và là lời từ chối **mạnh hơn** vì không xác nhận thành viên có tồn tại), hoặc 200 với list rỗng. Chỉ một 200 **có dữ liệu** mới là rò rỉ.
5. So rollup của session user với rollup của thành viên.
   → Kỳ vọng: khác nhau — thành viên chưa đăng ký gì.
**Dọn dẹp:** không có gì để xoá; deal do admin đăng ký ở lại trên partner Referral dùng chung (deal tích luỹ — đã chấp nhận).
**Kỳ vọng tổng thể:** rollup trả đúng bản ghi của thành viên đó, phạm vi do JWT quyết định.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Query `partnerId` đã bị BE bỏ ở PR #204 (2026-10-29), nên bước 6 cũ bị bỏ và BUG-API-054 đã CLOSE (tham số bị validate rồi bỏ qua không còn tồn tại). Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: FAILED có chủ đích ở bước 6 — `be_gap` **BUG-API-054** (tách ra từ BUG-API-023, vốn hoá ra gồm **hai** defect) (đo lại 2026-10-20, run_20261020_163754). **Bước 5 giờ PASS:** rollup đã phân biệt được giữa các thành viên, tức **path param** `userId` đã được tôn trọng — nửa của BUG-API-023 ghi trên TC này đã được fix. **Bước 6 vẫn FAIL:** truyền id của partner khác vào **query param** `partnerId` vẫn trả về deal của chính partner này — tham số được validate là mongodb id rồi **bỏ qua**. Không rò dữ liệu (JWT vẫn giới hạn phạm vi) nhưng tham số này là giả. Triage báo SIGNATURE CHANGED. BUG-API-023 đã CLOSE ngày 2026-10-20 cho phần path param, còn phần query param được ghi thành bug riêng **BUG-API-054** (Minor / P3), theo luật 1 lỗi = 1 bug. **Bước 4** cũng đã sửa: nó kỳ vọng 200 + rỗng cho lần đọc chéo partner, nhưng BE giờ trả 404, nên bước này sập vì chính câu trả lời **tốt hơn** và bước 5-6 chưa từng chạy tới cho đến 2026-10-20.

#### PARTNER_API_PARTNER_TEAM_004
**Mô tả:** Bản negative của _003: thiếu query bắt buộc `partnerId`, status enum sai, và id ma / sai định dạng ở cả path lẫn query.
**Điều kiện tiên quyết:** Phiên portal của admin Referral cố định (`referral_portal`). Không đăng ký deal — TC này về từ chối, không về dữ liệu.
**Các bước:**
1. GET deals với status='bogus'.
   → Kỳ vọng: HTTP 400, body liệt kê đủ mọi giá trị hợp lệ.
2. GET deals với userId ma, rồi userId sai định dạng.
   → Kỳ vọng: HTTP 404 và HTTP 400. Tự chứng minh — chính endpoint đang test phải báo.
**Dọn dẹp:** không có gì để xoá (chỉ đọc, trên phiên admin cố định).
**Kỳ vọng tổng thể:** mọi input sai bị từ chối bằng 4xx nêu rõ vấn đề; không bao giờ 5xx.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Ba case `partnerId` bị bỏ cùng tham số (BE PR #204, 2026-10-29); BUG-API-058 CLOSE vì không còn áp dụng — trước khi sửa, `partnerId` thiếu / sai định dạng / ma đều trả 200 (run_20261103_110246), tức là bị bỏ qua. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: FAILED có chủ đích ở bước 5 (`be_gap`, loại khỏi merge gate) — **BUG-API-058**. Một `partnerId` không tồn tại trả HTTP 200 kèm 0 dòng thay vì 404: **định dạng** của giá trị được validate (bước 3 từ chối `not-an-id` với 400) nhưng **sự tồn tại** thì không, nên một partner không có thật đọc lên y như một partner thật chưa có deal nào. **Không lộ dữ liệu** — 0 dòng đó không phải deal của người gọi. Bước 1–4 pass; bước 4 bắt đầu pass từ 2026-10-26, qua đó đóng BUG-API-032 và, ở phía positive trong _003, đóng BUG-API-023. Cần xác nhận với BE.

#### PARTNER_API_PARTNER_TEAM_005
**Mô tả:** Partner admin reset mật khẩu một thành viên và mở khoá thành viên bị khoá: POST /sa-partners-api/v1/partner/directory/users/{userId}/reset-password và /unlock. Cả hai được kiểm bằng **hiệu lực thật trên login**, không phải chỉ nhìn mã 2xx — `tempPassword` từ invite chính là mật khẩu đăng nhập của thành viên, nên chứng minh được mật khẩu cũ đã chết và mật khẩu mới dùng được. **Không cần đọc email.**
**Điều kiện tiên quyết:** Phiên portal của admin Referral cố định (`referral_portal`) và một member test cố định cùng partner, reset trước — không bao giờ là chính tài khoản admin.
**Các bước:**
1. Đăng nhập bằng member với mật khẩu (tạm) hiện tại.
   → Kỳ vọng: HTTP 200. Hỏng ở đây là hỏng tiền đề, không phải lỗi của feature.
2. Reset mật khẩu thành viên.
   → Kỳ vọng: HTTP 200; body có `tempPassword` **khác** cái của invite, và `userId` == đúng thành viên đã hỏi.
3. Đăng nhập bằng mật khẩu **CŨ**.
   → Kỳ vọng: HTTP 401 — reset đã thực sự có hiệu lực.
4. Đăng nhập bằng mật khẩu **MỚI**.
   → Kỳ vọng: HTTP 200 — credential trả về dùng được thật.
5. Nhập sai mật khẩu tới khi tài khoản bị khoá.
   → Kỳ vọng: tài khoản bị khoá; đo 2026-09-17 thì lần sai **thứ 4** trả "Too many failed login attempts. Try again in 30 minutes."
6. Đăng nhập bằng mật khẩu **ĐÚNG** khi đang bị khoá.
   → Kỳ vọng: vẫn bị từ chối — khoá không phải cho có.
7. Mở khoá thành viên.
   → Kỳ vọng: HTTP 200, `userId` == đúng thành viên đã hỏi.
8. Đăng nhập lại bằng mật khẩu đúng.
   → Kỳ vọng: HTTP 200 — khoá đã được gỡ.
**Dọn dẹp:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Kỳ vọng tổng thể:** cả hai hành động làm đúng điều chúng báo: credential cũ chết, credential mới sống, và thành viên bị khoá chỉ đăng nhập lại được sau khi unlock.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: FAILED ở bước 4 từ 2026-10-13 — **BUG-API-045** (theo dõi trên PARTNER_API_AUTH_ACCESS_CONTROL_009): sau khi reset, mật khẩu cũ ĐÃ bị từ chối, nhưng trả 400 "Invalid credentials" thay vì 401. Bước 5–8 không chạy. Trước đây PASSED. Khác với các endpoint đọc ở _001/_003, cặp này **tôn trọng** path param `{userId}`. Ngưỡng khoá **không được quy định trong PRD** (§9.1 không nhắc lockout) — 4 lần / 30 phút là thực tế staging hôm nay, nên nếu BE đổi thì bước 5 sẽ đỏ chứ không trôi qua im lặng.

#### PARTNER_API_PARTNER_TEAM_009
**Mô tả:** Bản negative của _005: userId ma, userId sai định dạng, và hành vi khi **lặp lại** mỗi hành động.
**Điều kiện tiên quyết:** Phiên portal của admin Referral cố định (`referral_portal`) và một member test cố định cùng partner, reset trước.
**Các bước:**
1. reset-password và unlock với userId ma.
   → Kỳ vọng: cả hai bị từ chối kèm thông báo not-found. Tự chứng minh — chính endpoint đang test phải báo.
2. reset-password và unlock với userId sai định dạng.
   → Kỳ vọng: HTTP 400 "Invalid id" cả hai.
3. Reset hai lần liên tiếp, rồi thử mật khẩu của lần **thứ nhất**.
   → Kỳ vọng: hai lần reset trả mật khẩu khác nhau, và mật khẩu đầu **không còn đăng nhập được** — credential cấp lại phải thay thế credential trước.
4. Unlock hai lần trên thành viên **không** bị khoá.
   → Kỳ vọng: no-op, không 5xx và không bị từ chối — gỡ cái không có không phải là lỗi.
**Dọn dẹp:** không có gì để xoá — tài khoản cố định được dùng lại, lần reset của test kế tiếp đưa member về trạng thái sạch.
**Kỳ vọng tổng thể:** mục tiêu không hợp lệ bị từ chối, và lặp lại hành động cho hành vi đúng thiết kế.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED. Công thức 409-hoặc-idempotent của rule 8 **không** áp dụng ở đây — không endpoint nào tạo resource, nên lặp lại là *mutating action* và hành vi đúng phải **probe** chứ không suy đoán (2026-09-17: reset cấp lại, unlock no-op). userId ma bị từ chối bằng **400** thay vì 404; đó là quy ước ghost-id toàn service (helper `Method.findById` dùng chung ném `BadRequestException`), được theo dõi như một **họ lỗi** chứ không mở bug riêng cho từng endpoint — TC này assert **việc từ chối** và thông báo not-found, tức phần thực sự bảo vệ người gọi.

#### PARTNER_API_PARTNER_TEAM_008
**Mô tả:** Mời trùng email hai lần thì bị từ chối và không tạo thành viên thứ hai (rule 8 — duplicate/idempotency cho POST tạo resource).
**Điều kiện tiên quyết:** Phiên portal của admin Referral cố định (`referral_portal`). Lời mời đầu tiên bị huỷ khi dọn dẹp.
**Các bước:**
1. Mời một thành viên.
   → Kỳ vọng: HTTP 201 kèm userId.
2. Mời lại **đúng email đó**.
   → Kỳ vọng: HTTP 409 Conflict, "A partner user with email ... already exists" (đã probe 2026-09-16).
3. Lấy danh sách và đếm số thành viên mang email đó.
   → Kỳ vọng: đúng 1 — 409 mà vẫn ghi thêm dòng là lỗi nặng hơn.
**Dọn dẹp:** huỷ lời mời (SA cancel-invitation); tài khoản cố định giữ nguyên.
**Kỳ vọng tổng thể:** bản trùng bị từ chối bằng 409 và danh sách không đổi.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: PASSED. Tách thành TC riêng thay vì bước cuối của _001: một lần trùng mà fail ở đó sẽ nhuộm đỏ cả luồng create và đọc lên thành "invite hỏng".

#### PARTNER_API_PARTNER_TEAM_006
**Ghi chú (BLOCKED):** Đổi tên từ `PARTNER_API_TEAM_REFERRAL_LINKS_001`. Endpoint referral vắng khỏi spec đã deploy (xác nhận 2026-06-30: 0 referral path; vẫn vắng trong 101 route của `v26 @ 0b35609`, 2026-09-16). GET /v1/partner/referral-links chưa implement. Unblock khi BE ship API referral-links.

#### PARTNER_API_PARTNER_TEAM_007
**Ghi chú (BLOCKED):** Đổi tên từ `PARTNER_API_TEAM_REFERRAL_LINKS_002`. POST /v1/partner/referral-links (tạo link tracking campaign) chưa implement. Lưu ý thêm: §3-E và §8.4 (Referral Attribution) đang là **Rejected / On Hold** trong `partner_requirement.xlsx`, nên có thể sẽ không được build.

#### PARTNER_API_PARTNER_TEAM_010
**Mô tả:** Bản sinh đôi phía partner-admin của route disable/enable, và phần đáng giá nằm ở chỗ **quyền của nó dừng ở đâu**. Bốn ranh giới, mỗi cái rò ra là một kiểu hỏng khác nhau: tự khoá chính mình phải bị chặn, nếu không một admin có thể khoá cả org ra khỏi chính nó; thành viên của partner khác phải nhận đúng 404 như một id chưa từng tồn tại, nếu không directory thành công cụ liệt kê user id của org khác; org phải tự gỡ được lệnh khoá **của chính mình**; và lệnh khoá cấp SA **không được** gỡ từ phía partner, nếu không việc đình chỉ một user vì tuân thủ chỉ kéo dài tới khi partner để ý.
**Setup (tiền đề):** Org A: Phiên portal của admin Referral cố định (`referral_portal`) thao tác trên hai member test cố định của chính partner đó (test kế tiếp sẽ enable lại); org B: admin Channel cố định (`channel_portal`).
**Các bước:**
1. Setup: hai org partner, mỗi bên một phiên portal.
   → Kỳ vọng: cả hai phiên hoạt động và org A có thành viên để thao tác.
2. Admin khoá một thành viên của **chính org mình** → 200.
   → Kỳ vọng: HTTP 200 và thành viên đọc ra `status: "suspended"`.
3. Tự khoá **chính mình** bị từ chối.
   → Kỳ vọng: 400 "You cannot disable your own account".
4. Thành viên của **org khác** bị từ chối y như id ma.
   → Kỳ vọng: thành viên org khác và id ma trả **cùng** một mã 4xx (đo được: 404), nên không cái nào xác nhận user của org kia có tồn tại.
5. Thành viên vừa bị khoá được chính admin đó mở lại.
   → Kỳ vọng: HTTP 200 — org phải tự gỡ được hành động của mình.
6. User do **SA** khoá thì **không** được mở từ phía partner.
   → Kỳ vọng: **409** "Contact your programme manager".
7. Lệnh khoá của SA giành quyền **kể cả khi user đã bị khoá sẵn**.
   → Kỳ vọng: khi partner khoá thành viên **trước** rồi SA khoá cùng tài khoản đó, partner admin vẫn **không** mở lại được — **409**.
**Teardown:** không có gì để xoá; các member bị khoá sẽ được lần reset của test kế tiếp enable lại.
**Kỳ vọng tổng:** Partner admin chỉ thao tác trong org của mình và không gỡ được lệnh khoá của SA, bất kể hai lệnh khoá được áp theo thứ tự nào.
**Ghi chú:** PASSED 2026-11-03 (run_20261103_123019) trên tài khoản cố định. Bước 7 giờ PASS (partner enable lại sau khi SA khoá một user partner đã khoá trước thì bị từ chối 409) — BUG-API-053 đã CLOSE, gỡ `be_gap`. Trước đó BLOCKED: từ 2026-10-29 user được mời chỉ đăng nhập được sau khi kích hoạt qua mail, và staging giới hạn 50 lời mời / người gọi / 24 giờ. Trước đó: Bước 2–6 **PASS**, kể cả cái 409 đã tài liệu hoá ở bước 6. Bước 7 lộ ra defect: **cái 409 chỉ đúng khi SA khoá một user đang ACTIVE**. Nếu partner khoá thành viên trước rồi SA mới khoá cùng tài khoản đó, lệnh của SA trả 200 nhưng **quyền sở hữu khoá vẫn thuộc về partner**, nên org chỉ việc enable lại (HTTP 200) là lệnh khoá của SA biến mất. **Thứ tự thao tác quyết định ai sở hữu lệnh khoá.** Đã kiểm song song hai đường ngày 2026-10-16: đường sạch → 409, đường xếp chồng → 200. Đã ghi thành **BUG-API-053** (Major / P1) ngày 2026-10-20, đo lại vẫn nguyên trong run_20261020_144710.

### API · RESOURCES_SANDBOX

#### PARTNER_API_RESOURCES_SANDBOX_001
**Ghi chú (BLOCKED):** Endpoint sandbox vắng khỏi spec đã deploy (xác nhận 2026-06-30: 0 sandbox path). Không có API để request reset sandbox / apply một profile. Unblock khi BE ship module sandbox.

#### PARTNER_API_RESOURCES_SANDBOX_002
**Ghi chú (BLOCKED):** Endpoint sandbox vắng (0 sandbox path, 2026-06-30); cũng là một CRON theo lịch (auto-reset hàng tuần, mặc định off). Không có API để trigger/quan sát. Unblock khi BE ship sandbox + một job trigger.

#### PARTNER_API_RESOURCES_SANDBOX_003
**Ghi chú (BLOCKED):** Endpoint sandbox vắng (0 sandbox path, 2026-06-30). Không có API để chạy reseed một profile (SMB/Mid-market/Enterprise) hay assert việc hoàn thành ≤5 phút.
### API · DASHBOARD_DATA

#### PARTNER_API_DASHBOARD_DATA_001
**Mô tả test:** Stats dashboard của partner: GET /sa-partners-api/v1/partner/portal/dashboard trả về schema KPI (partner JWT).
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET dashboard partner.
   → Expected: HTTP 200; envelope {statusCode, data{}, message}; `data` là một object không rỗng.
2. Verify schema KPI + không lộ field nhạy cảm.
   → Expected: `data` có các section 'partner' (tier/status/openDealsCount), 'deals', 'commissions'; không có key password/token/secret/credential.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Expected (tổng):** Dashboard partner trả về schema KPI well-formed, không lộ credential.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. Endpoint PARTNER-PORTAL (cần một partner JWT, không phải SA token; SA token → 401). Không có negative invalid-input (không param); 401 auth thuộc về Auth & Access Control. Idempotency: GET read-only → N/A.
#### PARTNER_API_DASHBOARD_DATA_002
**Mô tả:** Partner đọc KPI pipeline của chính mình (GET /sa-partners-api/v1/partner/portal/deals/stats). Chứng minh aggregate bị chặn phạm vi theo caller, được tính thật chứ không phải stub, và không mang khối provisioning vốn chỉ dành cho SA.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET stats của partner (trước).
   → Mong đợi: HTTP 200; total/openCount/conflictedCount/wonEstimatedAcvCents đều có, kiểu `int`, >= 0; byStatus đủ 7 status và byType đủ 4 type, zero-filled; sum(byStatus) = total.
2. Kiểm payload có `byProvisioningState` không.
   → Mong đợi: KHÔNG có. Đây là field SA-only (AC-19/AC-20, §2.1), nó lộ watchdog provisioning nội bộ, gồm cả số tenant đang OVERDUE.
3. Đăng ký một deal rồi GET stats lại.
   → Mong đợi: total, byStatus[<status của deal>] và byType[<type của deal>] mỗi cái hơn trước đúng 1; sum(byStatus) = total.
4. Filter theo status của deal đó, rồi theo một status khác.
   → Mong đợi: mỗi total sau filter bằng bucket của status đó ở bước 3.
**Teardown:** không có — deal vừa đăng ký ở lại partner dùng chung (không có endpoint xoá).
**Mong đợi (tổng thể):** aggregate KPI bị chặn theo caller, đếm đúng, và không có field SA-only.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Bước 2 là bước chịu lực. Swagger example CÓ show `byProvisioningState` ở route này vì hai surface dùng chung một response DTO, tức đọc spec sẽ ra kết luận ngược với quy tắc; đo 2026-09-24 thì implementation đúng còn example mới là cái sai. Bước 3 là thứ chứng minh aggregate được tính thật chứ không stub — chỉ chạm được ở đây vì partner sở hữu chính dữ liệu nó đếm.

#### PARTNER_API_DASHBOARD_DATA_003
**Mô tả:** Cặp negative của _002: status ngoài enum, và search không khớp gì.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET stats với status='bogus'.
   → Mong đợi: HTTP 400 liệt kê đủ bảy status hợp lệ.
2. GET stats với từ khoá search không khớp prospect nào.
   → Mong đợi: HTTP 200 với total = 0 và các bucket vẫn zero-filled đầy đủ — không bao giờ là lỗi.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Mong đợi (tổng thể):** filter không hợp lệ bị từ chối, kết quả rỗng được phân biệt với thất bại.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. Bước 2 quan trọng hơn vẻ ngoài của nó: dashboard phải phân biệt được "không có kết quả" với "request lỗi", và nếu bỏ bucket khi không khớp thì nó sẽ render ô trống thay vì số 0.

> **Aggregate v26 (thêm 2026-10-15).** `GET /v1/partner/portal/dashboard` giờ là **một** call nuôi mọi tile — trước đây browser tự tính từ một trang deal nên sai khi vượt 100 dòng. Shape đo được: năm section `partner` / `deals` / `commissions` / `pipeline` / `clients`. Endpoint **không có tham số nào**, nên _004.._008 không có negative kiểu input sai (401 thuộc feature Auth & Access Control) và không có case idempotency (GET chỉ đọc); _006 và _008 đóng vai trò guard/negative của đợt này. Theo tài liệu BE §3: `tier` bị **giữ lại có chủ đích** trong khi sửa phép tính đa tiền tệ, các tổng commission **bằng 0** cho tới khi bật accrual (G5-1), và `clients.byLifecycleState` luôn chỉ có `active` — các TC này **assert đúng thực tế đó** thay vì chống lại.

#### PARTNER_API_DASHBOARD_DATA_004
**Mô tả:** Dashboard v26 là một call nuôi mọi tile, nên hình dạng của nó là hợp đồng mà cả màn hình dựa vào. _001 đã chứng minh có ba section; TC này chốt đủ năm và **đúng tập khoá**: một status deal lạ là giá trị không có tile nào render, còn thiếu một status là một tile lặng lẽ trống. Mọi số đếm phải là số nguyên không âm, nếu không sẽ hiện "NaN".
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Có đủ năm section đã tài liệu hoá.
   → Kỳ vọng: `partner`, `deals`, `commissions`, `pipeline`, `clients` đều có trong `data`.
2. `deals` mang **đúng** các status đã tài liệu hoá.
   → Kỳ vọng: đúng registered / approved / in_progress / won / lost / expired / rejected — không thừa, không thiếu khoá nào.
3. `commissions`, `pipeline` và `clients` cũng khớp.
   → Kỳ vọng: `commissions` = 5 khoá *Cents; `pipeline` = openCount / openEstimatedAcvCents / closingCount; `clients` = total / activeTotal / byLifecycleState, với đúng ba state active / suspended / churned.
4. Mọi số đếm là số nguyên không âm.
   → Kỳ vọng: mọi counter là `int` (không null, không chuỗi, không bool) và ≥ 0, trừ `clawbackExposureCents` được phép âm.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Kỳ vọng tổng:** Dashboard trả về năm section với đúng các khoá đã tài liệu hoá và counter đúng kiểu.
**Ghi chú (FAILED — BUG-API-068):** 2026-11-16 (run_20261116_131552, chạy lại run_20261116_134616): bước 3–4 fail — mục `commissions` có thêm key `"_id": null` (group key của MongoDB), ở cả partner Channel lẫn Referral; các mục khác không bị. Trước đó: PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED (2026-10-15).

#### PARTNER_API_DASHBOARD_DATA_005
**Mô tả:** Lý do tồn tại của endpoint này là vì trước đây browser tự tính các tile từ một trang deal và tính sai. Nên các con số phải nhất quán với nhau: `pipeline.openCount` bằng `partner.openDealsCount` (hai tile, một sự thật), `openCount` bằng tổng ba status mở, và `closingCount` là **tập con** của `deals.in_progress` — tài liệu BE nói rõ không được cộng nó vào các số đếm deal. Sau đó đăng ký một deal thật để chứng minh aggregate được tính **sống** chứ không phải trả số cũ.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Partner đọc pipeline của mình.
   → Kỳ vọng: `pipeline.openCount` là số nguyên ≥ 0.
2. `openCount` và `partner.openDealsCount` là **một** sự thật.
   → Kỳ vọng: hai field bằng nhau trong cùng một response.
3. Đăng ký một deal làm aggregate nhích đúng 1.
   → Kỳ vọng: `deals.registered` và `pipeline.openCount` mỗi cái tăng đúng 1.
4. openCount là tổng status mở, closingCount là tập con.
   → Kỳ vọng: `openCount == registered + approved + in_progress`; `closingCount <= deals.in_progress`; hai field open-count vẫn khớp sau khi ghi.
**Teardown:** không có — deal vừa đăng ký ở lại partner dùng chung (không có endpoint xoá).
**Kỳ vọng tổng:** Pipeline trên dashboard nhất quán với chính nó và nhúc nhích theo deal thật.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED (2026-10-15).

#### PARTNER_API_DASHBOARD_DATA_006
**Mô tả:** Contract của khối `tier` trên dashboard — chính là dữ liệu panel Tier & Performance của portal hiển thị (T12M ARR, "<số tiền> more to <tier kế>", thanh progress). Khối phải đủ field và đúng kiểu, tên tier phải nằm trên thang tier của chương trình với `nextTier` cao hơn `current` đúng một bậc, phải khớp với nhãn tier của chính partner, và một partner MỚI TẠO phải có đúng các giá trị khởi đầu.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Dashboard có khối tier với mọi field đúng kiểu.
   → Kỳ vọng: `data.tier` là object có `current`, `projectedTier`, `nextTier`, `arrCents`, `remainingToNextCents`, `progressPct`, `currency`; các field cents là số nguyên ≥ 0, `progressPct` là số trong 0..100, `currency` là mã ISO 3 chữ cái.
2. Tên tier nằm trên thang tier; `nextTier` cao hơn `current` đúng một bậc.
   → Kỳ vọng: `current` và `projectedTier` thuộc registered / select / advanced / premier; `nextTier` là tier ngay sau `current` (không có khi đã ở premier).
3. Khối tier khớp với nhãn tier của partner.
   → Kỳ vọng: `partner.tier` có và bằng `tier.current`.
4. Vị trí trên thang tier nhất quán.
   → Kỳ vọng: ở bậc cao nhất (`nextTier` không có) thì `remainingToNextCents` = 0 và `progressPct` = 100; thấp hơn thì `remainingToNextCents` > 0 và `progressPct` < 100.
**Teardown:** không có — chỉ đọc.
**Kỳ vọng tổng:** Khối tier của dashboard đầy đủ, đúng thang tier và nhất quán với partner.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED 2026-10-22 (partner mới: registered → select, arrCents 0, remainingToNextCents 5.000.000, progressPct 0, USD). Negative: GET không có tham số — không có input sai để thử. Idempotency: chỉ đọc, N/A. **Lịch sử:** đến 2026-10-22 TC này là GUARD kiểm khối tier KHÔNG tồn tại (BE cố ý không trả tier khi phép tính đa tiền tệ còn sai). Ngày 2026-10-22 BE trả `data.tier` kèm `currency` rõ ràng và FE dựng lại panel Tier & Performance trên đó (đã đóng BUG-UI-014 / BUG-UI-007), nên guard được viết lại thành TC kiểm contract này (team quyết định 2026-10-22).

#### PARTNER_API_DASHBOARD_DATA_007
**Mô tả:** Năm tile tiền mà UI **không được** đem cộng trừ với nhau. `earnedYtdCents` và `totalPaidCents` **đều** là năm-đến-nay nhưng đếm theo hai đồng hồ khác nhau — một theo ngày accrual, một theo ngày trả — nên một khoản accrual tháng 12 và trả tháng 1 rơi vào hai năm khác nhau ở hai field. Trừ chúng cho nhau là vô nghĩa. Thứ **luôn đúng** là năm-đến-nay không thể lớn hơn trọn đời, và bất biến đó đúng ở mọi giá trị, kể cả các số 0 mà staging trả hôm nay.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Đủ năm tổng commission và đều là số nguyên.
   → Kỳ vọng: có đủ 5 khoá và mọi giá trị là `int` theo đơn vị nhỏ (cents).
2. Năm-đến-nay không bao giờ vượt trọn đời.
   → Kỳ vọng: `earnedYtdCents <= totalEarnedCents`.
3. Số tiền theo đơn vị nhỏ và không có tiền tệ để đoán.
   → Kỳ vọng: mọi khoá kết thúc bằng `Cents`; pending và paid không âm. Việc **không có** mã tiền tệ được ghi nhận như gap đã tài liệu hoá (§3) để FE không hard-code `$`.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Kỳ vọng tổng:** Các tổng commission trên dashboard tuân thủ đúng số học đã tài liệu hoá.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED (2026-10-15) trên nền toàn số 0. Các bất biến không phụ thuộc giá trị nên vẫn có ý nghĩa khi bật commission accrual.

#### PARTNER_API_DASHBOARD_DATA_008
**Mô tả:** Dashboard nhúng **nguyên** document partner, nên trạng thái workflow nội bộ đi thẳng ra màn hình của partner. `approvalChain`, `approvalRequesterId`, `requiredApprovers` và `approvedBy` cho partner biết **ai trong BlazeUp** duyệt nó và hồ sơ của nó cần bao nhiêu lượt duyệt; `__v` và `schemaVersion` là bookkeeping thô của tầng lưu trữ. _001 đã phủ phần rò kiểu credential (password/token/secret); TC này nói về các field workflow nội bộ của SA — không phải bí mật, nhưng không phải việc của partner.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Đọc object partner trên dashboard.
   → Kỳ vọng: trả về object `partner` khác rỗng.
2. Không field workflow nội bộ nào của SA lọt sang partner.
   → Kỳ vọng: không có internalNotes / assignedSaUserId / approvalChain / approvalRequesterId / requiredApprovers / approvers / approvedBy.
3. Cũng không có bookkeeping thô của database.
   → Kỳ vọng: không có `__v` lẫn `schemaVersion` — bề mặt cho partner phải là một view đã map, không phải document thô.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Kỳ vọng tổng:** Object partner trên dashboard chỉ mang các field dành cho partner.
**Ghi chú (FAIL theo thiết kế — `be_gap`, BUG-API-046):** 26/11/2026 (run_20261126_124652): bước 3 PASS — BUG-API-047 CLOSE 27/11/2026, marker chỉ còn BUG-API-046; bước 2 vẫn FAIL. Trước đó (2026-10-16): FAIL (BUG-API-046, BUG-API-047 — unchanged) 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: Bước 2 bắt được `approvalChain`, `approvalRequesterId`, `requiredApprovers`, `approvedBy` (**BUG-API-046** — partner đọc được ai duyệt hồ sơ của mình và cần bao nhiêu lượt duyệt); bước 3 bắt được `__v`, `schemaVersion` (**BUG-API-047** — vệ sinh hợp đồng, Minor). Cả hai cùng **một gốc**: dashboard serialize **document partner thô** thay vì một view đã map, nên mục §5 trong tài liệu BE "trim profile và dashboard `partner` về allow-list" nhiều khả năng đóng được cả hai. Vẫn tách riêng, vì một allow-list làm nửa vời có thể che các field approval mà bỏ sót các field storage.

> **SA partner analytics (thêm 2026-10-20, PR #148).** `GET /v1/sa/partner-analytics` là bản phía SA của dashboard partner: một lần đọc tổng hợp, vì trước đây trang Analytics của SA tự tính số liệu trong browser từ 100 partner và 100 deal đầu tiên. Xếp vào DASHBOARD_DATA thay vì mở mã feature mới (QA quyết 2026-10-20), để giữ các mã 17+ cho năm feature trong plan còn chưa có mã. Tiền được báo theo từng loại tiền tệ, không quy đổi; `scopes` cho biết số liệu nào chạy theo khoảng ngày. Mọi tính chất tài liệu nêu đều đúng — không phát hiện defect.

#### PARTNER_API_DASHBOARD_DATA_009
**Mô tả:** Trang Analytics của SA dựng trên đúng một call này, nên hình dạng của nó là hợp đồng. Ngoài việc có mặt, các bảng phân rã partner phải **cộng lại đúng bằng tổng** — ba tile mỗi cái ra một con số là ba sự thật khác nhau về cùng một chương trình — và bảng xếp hạng chỉ được lộ các field không nhạy cảm đã tài liệu hoá về **partner khác**.
**Setup (tiền đề):** Không — chỉ đọc, token SA.
**Các bước:**
1. Có đủ tám section đã tài liệu hoá.
   → Kỳ vọng: `generatedAt`, `reportingCurrency`, `range`, `scopes`, `partners`, `topPartners`, `deals`, `commissions`.
2. Không truyền tham số nghĩa là toàn thời gian, báo bằng USD.
   → Kỳ vọng: `range` = `{from: null, to: null, allTime: true}`, `reportingCurrency` = USD, `generatedAt` cách hiện tại không quá 5 phút.
3. `scopes` ánh xạ từng số liệu đúng như tài liệu.
   → Kỳ vọng: partners / topPartners / commissionsClawbackExposure = `snapshot`; deals / commissionsPending = `range`.
4. Mọi bảng phân rã partner cộng lại đúng bằng tổng.
   → Kỳ vọng: `byStatus`, `byTier` và `byType` mỗi cái cộng ra đúng `partners.total`, và `activeCount` bằng `byStatus.active`.
5. Bảng xếp hạng được sắp xếp và không lộ field nhạy cảm.
   → Kỳ vọng: tối đa `limit` dòng, sắp theo `tierArrCents` giảm dần, mỗi dòng chỉ có id / name / code / tier / type / status / tierArrCents.
**Teardown:** không (chỉ đọc).
**Kỳ vọng tổng:** Envelope analytics của SA đầy đủ và các con số partner khớp nhau.
**Ghi chú:** PASSED (2026-10-20). Đo được 5.096 partner, và cả ba bảng phân rã đều cộng ra đúng con số đó.

#### PARTNER_API_DASHBOARD_DATA_010
**Mô tả:** Lý do PR #148 tồn tại: một deal 2,4 tỷ VND từng bị đọc thành 2,4 tỷ USD. Vì vậy analytics báo won ACV theo **mỗi loại tiền tệ một dòng**, không quy đổi. TC giữ các dòng đúng với số học của chính chúng — mỗi loại tiền một dòng, trung bình bằng tổng chia số lượng, đúng thứ tự tài liệu — và đối chiếu số đếm với funnel, để không dòng nào bị đếm hai lần hay bị mất. Các deal won không có currency (mọi deal trước PR #148) gom thành dòng `currency: null` — đó là giá trị hợp lệ và phải được sắp như mọi dòng khác.
**Setup (tiền đề):** Không — chỉ đọc, token SA.
**Các bước:**
1. Đọc các dòng won-ACV theo từng loại tiền.
   → Kỳ vọng: `deals.wonAcvByCurrency` là một danh sách các dòng.
2. Mỗi loại tiền một dòng, mỗi dòng nhất quán nội bộ.
   → Kỳ vọng: không loại tiền nào xuất hiện hai lần, và `averageCents` của mỗi dòng bằng `totalCents / wonCount` (±1 do làm tròn).
3. Các dòng sắp theo wonCount, bằng nhau thì theo mã tiền.
   → Kỳ vọng: `wonCount` giảm dần; dòng `null` đứng theo số lượng của nó, không bị dồn xuống cuối.
4. Các dòng khớp với funnel — không mất, không trùng.
   → Kỳ vọng: Σ `wonCount` = `funnel.won` + `funnel.excludedDirectAttach`, và `commissions.byCurrency` không có dòng currency null.
**Teardown:** không (chỉ đọc).
**Kỳ vọng tổng:** Won ACV được báo theo từng loại tiền và khớp với funnel.
**Ghi chú:** PASSED (2026-10-20). Đo được: 278 deal won không có currency + 5 deal USD = 283 = 261 won + 22 direct-attach. Hôm nay dòng null đứng **đầu** vì nó có nhiều deal nhất.

#### PARTNER_API_DASHBOARD_DATA_011
**Mô tả:** Mỗi bước funnel là tập con của bước trước, nên registered ≥ approved ≥ closed ≥ won. Ba tỉ lệ phải **đúng bằng** những gì các số đếm đó suy ra — tính lại ở đây chứ không tin sẵn — dưới dạng phân số 0–1 làm tròn 4 chữ số. Và một tỉ lệ không có mẫu số thì phải là `null`, không phải 0: "tỉ lệ thắng 0%" và "chưa đóng deal nào" là hai câu khác nhau, và trang được hướng dẫn hiện câu thứ hai là "n/a".
**Setup (tiền đề):** Không — chỉ đọc, token SA.
**Các bước:**
1. Các bước funnel là luỹ tiến.
   → Kỳ vọng: registered ≥ approved ≥ closed ≥ won.
2. Mỗi tỉ lệ đúng bằng những gì số đếm suy ra.
   → Kỳ vọng: approvalRate = approved/registered, winRate = won/closed, overallRate = won/registered, mỗi cái làm tròn 4 chữ số và nằm trong [0, 1].
3. Khoảng thời gian không có deal nào thì tỉ lệ là null, không phải 0%.
   → Kỳ vọng: với `to=2000-01-02` mọi tỉ lệ đều là `null`.
**Teardown:** không (chỉ đọc).
**Kỳ vọng tổng:** Funnel luỹ tiến và các tỉ lệ chính xác, null khi không xác định.
**Ghi chú:** PASSED (2026-10-20). Đo được 2174 ≥ 593 ≥ 315 ≥ 261; ba tỉ lệ khớp chính xác với phân số tính lại.

#### PARTNER_API_DASHBOARD_DATA_012
**Mô tả:** "Tháng 7 đến tháng 9" là `from=2026-07-01&to=2026-10-01`, nên ranh giới mà sai chiều là đếm trùng hoặc bỏ sót nguyên một ngày ở mỗi mép tháng. Ranh giới được chứng minh trên **một deal do chính test đăng ký**, tại đúng `createdAt` của nó, với cửa sổ rộng **một mili-giây** — hẹp tới mức không deal nào khác trên staging lọt vào được. Scope cũng được giữ: deal chạy theo khoảng ngày, số partner thì không.
**Setup (tiền đề):** Partner active đã seed + plan đã publish; đăng ký một deal và đọc `createdAt` của nó.
**Các bước:**
1. Setup: đăng ký một deal và đọc đúng createdAt.
   → Kỳ vọng: deal mang `createdAt` chính xác tới mili-giây.
2. `from` là **INCLUSIVE** — cửa sổ bắt đầu tại createdAt có đếm deal đó.
   → Kỳ vọng: `from=createdAt, to=createdAt+1ms` → `deals.total` ≥ 1.
3. `to` là **EXCLUSIVE** — cửa sổ kết thúc tại createdAt thì không.
   → Kỳ vọng: `from=createdAt−1ms, to=createdAt` → `deals.total` = 0.
4. Offset được đổi sang UTC và trả về theo UTC.
   → Kỳ vọng: `from=2026-10-01T00:00:00+07:00` đọc ra `2026-09-30T17:00:00.000Z`.
5. Deal chạy theo khoảng ngày; số partner thì không.
   → Kỳ vọng: `partners.total` y hệt nhau giữa cửa sổ 1 ms và toàn thời gian; `deals.total` nhỏ hơn.
**Teardown:** Partner đã seed do fixture của nó xoá.
**Kỳ vọng tổng:** `from` inclusive, `to` exclusive, và mỗi số liệu giữ đúng scope của nó.
**Ghi chú:** PASSED (2026-10-20).

#### PARTNER_API_DASHBOARD_DATA_013
**Mô tả:** Negative đối ứng của _009.._012. Từ chối là câu trả lời an toàn duy nhất cho một filter sai: một ngày bị BE âm thầm hiểu khác (date-time không có offset bị đọc thành giờ địa phương, hoặc khoảng ngày đảo ngược bị đọc thành rỗng) sẽ ra những con số trông hợp lý nhưng sai. Cả hai mép của `topLimit` cũng được chứng minh là **được chấp nhận**, để các lần từ chối là kiểm tra khoảng chứ không phải tham số bị hỏng. Chạy hết các case và gom lỗi.
**Setup (tiền đề):** Không — chỉ đọc, token SA.
**Các bước:**
1. `topLimit` ngoài 1..50 bị từ chối; hai mép được chấp nhận.
   → Kỳ vọng: 0, 51 và "abc" trả 400; 1 và 50 trả 200 với tối đa đúng số dòng đó.
2. Ngày sai định dạng hoặc thiếu offset bị từ chối.
   → Kỳ vọng: `2026-13-01`, `01/07/2026` và `2026-07-01T00:00:00` (không offset) đều trả 400.
3. Khoảng ngày bất khả bị từ chối, không bị đọc thành rỗng.
   → Kỳ vọng: khoảng đảo ngược, `from == to`, ngày trước 2000-01-01 và sau 2100-01-01 đều trả 400.
**Teardown:** không (chỉ đọc).
**Kỳ vọng tổng:** Mọi truy vấn analytics không hợp lệ đều bị từ chối với 400.
**Ghi chú:** PASSED (2026-10-20). Mỗi lần từ chối đều mang đúng câu thông báo trong tài liệu, vd "Invalid date range: from must be earlier than to".

#### PARTNER_API_DASHBOARD_DATA_014
**Mô tả:** Negative. Lần đọc analytics trải trên **mọi** partner — riêng bảng xếp hạng đã nêu tên các partner khác cùng ARR của họ — nên nó phải đóng với mọi thứ ngoài token SA. Partner nào đọc được sẽ thấy vị trí của đối thủ trong chương trình.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Setup: một phiên partner-portal.
   → Kỳ vọng: phiên được thiết lập.
2. Token **PARTNER** bị từ chối.
   → Kỳ vọng: 401 hoặc 403.
3. Không có token cũng bị từ chối.
   → Kỳ vọng: 401.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Kỳ vọng tổng:** SA analytics chỉ trả lời token SA.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED (2026-10-20). Cả hai đều trả 401.

### API · CRM_INTEGRATION

> Tất cả BLOCKED — CRM connector downstream (event được consume bởi service connectors/CRM, không tiếp cận được từ domain này). Các event quan sát được qua API đã được cover bởi DEAL_010 / AUDIT_LOG_*; side-effect phía CRM ngoài phạm vi ở đây. Unblock khi việc verify CRM được expose cho QA.

#### PARTNER_API_CRM_INTEGRATION_001
**Ghi chú (BLOCKED):** "Deal registered → tạo opportunity trong dogfood CRM." Phía CRM không tiếp cận được.

#### PARTNER_API_CRM_INTEGRATION_002
**Ghi chú (BLOCKED):** "Deal protection extended → cập nhật meta opportunity CRM." Phía CRM không tiếp cận được.

#### PARTNER_API_CRM_INTEGRATION_003
**Ghi chú (BLOCKED):** "Deal lost → CRM Close Lost + close reason." Phía CRM không tiếp cận được.

#### PARTNER_API_CRM_INTEGRATION_004
**Ghi chú (BLOCKED):** "Deal expired → CRM mark stale + SA task." Phụ thuộc expiry CRON + CRM connector, cả hai không tiếp cận được.

#### PARTNER_API_CRM_INTEGRATION_005
**Ghi chú (BLOCKED):** "client.health_alert → CRM task." Phụ thuộc module MSP/client-health (cũng vắng) + CRM connector.

### API · EVENT_ARCHITECTURE

#### PARTNER_API_EVENT_ARCHITECTURE_001
**Ghi chú (BLOCKED):** Envelope/metadata Kafka là một thuộc tính event-bus internal không có API để soi trực tiếp. Sự hiện diện của event quan sát được một phần qua SA audit log (DEAL_010 / AUDIT_LOG_*), nhưng assertion "Kafka standard envelope" theo nghĩa đen không verify được qua API. Re-scope sang envelope audit-log, hoặc verify qua BE/infra.
### API · PARTNER_PORTAL

> Mọi endpoint partner-portal cần một PARTNER JWT (không phải SA token). Session được
> mint self-contained từ phía SA qua `utils.partner_portal.mint_partner_session`
> (create + approve partner, invite user, partner login). Mọi read endpoint là GET
> (read-only → idempotency N/A). Không phụ thuộc sa-plans trừ _002 (deal detail).

#### PARTNER_API_PARTNER_PORTAL_001
**Mô tả test:** Partner lấy profile account của chính mình: GET /partner/portal/profile.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET profile của chính mình.
   → Expected: HTTP 200; `data` là account của partner đang login (id==own, có code/email/tier/status); không có key password/token/secret/credential.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Expected (tổng):** Profile của chính mình được trả về, không lộ credential.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. Không param (không có input-negative; 401 → Auth feature). GET → idempotency N/A.

#### PARTNER_API_PARTNER_PORTAL_002
**Mô tả test:** Partner lấy deal của chính mình theo id: GET /partner/portal/deals/{id} — full record.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET deal của chính mình theo id.
   → Expected: HTTP 200; id trả về khớp; partnerId == partner đang login; có dealType/prospectName/status.
**Teardown:** không có — deal vừa đăng ký ở lại partner dùng chung.
**Expected (tổng):** Một partner có thể đọc full record của deal của chính mình.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Đối trọng negative (id không hợp lệ) là _012.

#### PARTNER_API_PARTNER_PORTAL_003
**Mô tả test:** Partner lấy các certification của chính mình: GET /partner/portal/certifications.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET các certification của chính mình.
   → Expected: HTTP 200; `data` là một list không rỗng.
2. Verify cert đã grant xuất hiện với schema đúng.
   → Expected: cert đã grant hiện diện với status + earnedAt + expiresAt.
**Teardown:** thu hồi chứng chỉ vừa cấp.
**Expected (tổng):** Cert của chính mình được list với schema đúng.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Đối trọng negative (filter không hợp lệ) là _013.

#### PARTNER_API_PARTNER_PORTAL_004
**Mô tả test:** Partner lấy commission summary của chính mình: GET /partner/portal/commissions/summary.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET commission summary của chính mình.
   → Expected: HTTP 200; totalEarnedCents/totalPendingCents/totalPaidCents là int không âm (+ clawbackExposureCents).
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Expected (tổng):** Total earned/pending/paid được trả về.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. Không param (không có input-negative); GET → idempotency N/A.

#### PARTNER_API_PARTNER_PORTAL_005
**Mô tả test:** Partner lấy các territory được gán của chính mình: GET /partner/portal/territories.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET các territory của chính mình.
   → Expected: HTTP 200; `data` là một list không rỗng; territory đã gán xuất hiện và mọi row scope theo partner (partnerId == own).
**Teardown:** xoá territory vừa gán.
**Expected (tổng):** Territory của chính mình được trả về, scoped.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Không param (không có input-negative); GET → idempotency N/A.

#### PARTNER_API_PARTNER_PORTAL_006
**Mô tả test:** Partner lấy tier commission rate của chính mình: GET /partner/portal/rates.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET commission rate của chính mình.
   → Expected: HTTP 200; `data` là một list tier rate well-formed (có thể rỗng cho tier registered — WARN-skip).
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Expected (tổng):** Rate theo tier được trả về dưới dạng một list.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. List rate rỗng cho một partner tier-registered trên staging (vẫn là một list well-formed). Không param (không có input-negative); GET → idempotency N/A.
#### PARTNER_API_PARTNER_PORTAL_007
**Mô tả:** Partner đọc danh mục module (GET /sa-partners-api/v1/partner/portal/modules) và chứng chỉ của team mình (GET .../portal/team/certifications). Phần chứng chỉ được chứng minh **bằng hiệu lực**: danh sách rỗng, SA cấp một cái, rồi cùng lời gọi đó trả về nó.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral). Được phép ghi dữ liệu (2026-11-02): deal tích lại (không xoá được), mọi thứ khác TC thêm vào đều được xoá. BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET danh mục module.
   → Kỳ vọng: HTTP 200; envelope {statusCode, data[], total, message}; total > 0; mọi dòng có `_id` và `name` không rỗng.
2. Lọc module theo `name`, lấy tên từ bước 1.
   → Kỳ vọng: chỉ các dòng đúng tên đó, và có ít nhất một dòng.
3. GET chứng chỉ của team **trước khi** cấp.
   → Kỳ vọng: một total ≥ 0 (ghi lại).
4. SA cấp `sales_certified` cho session user, rồi GET lại chứng chỉ team.
   → Kỳ vọng: total = trước hoặc trước + 1 (cấp lại là gia hạn); dòng của user có _id/partnerId/userId/certificationType/status/earnedAt; đúng loại chứng chỉ; status thuộc (active|expired|revoked); partnerId đúng partner gọi; không có key password/token/secret/credential.
5. Lọc theo `status`, rồi theo `certificationType`.
   → Kỳ vọng: mỗi filter chỉ trả dòng khớp, và **không** trả trang rỗng.
**Teardown:** thu hồi chứng chỉ vừa cấp.
**Kỳ vọng tổng thể:** cả hai endpoint đọc đều giới hạn đúng partner, đúng cấu trúc, và **phản ánh trạng thái** chứ không chỉ trả 200.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC); số đếm giờ so trước / sau thay vì so với số 0 của partner mới. Trước đây: PASSED. Bước 3 tồn tại để bước 4 có ý nghĩa — nếu partner đã sẵn có chứng chỉ thì assert "có chứng chỉ trong danh sách" vẫn pass kể cả khi lệnh cấp không hoạt động.

#### PARTNER_API_PARTNER_PORTAL_008
**Mô tả:** Bản negative của _007: giá trị ngoài enum, filter không khớp gì, phân trang sai, và view `groupByCategory`.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. Chứng chỉ team với status='bogus', rồi certificationType='bogus'.
   → Kỳ vọng: HTTP 400 cả hai; body của status liệt kê active|expired|revoked.
2. Module lọc theo tên không khớp gì.
   → Kỳ vọng: HTTP 200 với trang rỗng — không khớp **không phải** lỗi.
3. Module với limit=-1, limit=0, page='abc'.
   → Kỳ vọng: HTTP 400 cả ba.
4. Module với groupByCategory=true.
   → Kỳ vọng: các dòng **dùng được** — tên nhóm và các module trong nhóm.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Kỳ vọng tổng thể:** input sai bị từ chối, kết quả rỗng phân biệt với lỗi, và view gom nhóm dùng được.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: FAILED có chủ đích ở bước 3–4 — **BUG-API-026**. (a) `groupByCategory=true` trả 200 với 10 dòng, mỗi dòng **đúng bằng** `{"_id": "undefined"}` — chuỗi JavaScript `undefined` nằm ở chỗ đáng lẽ là id, không tên nhóm, không thành viên; view này **không dùng được**. (b) **Không** giá trị phân trang nào được validate: `limit=-1`, `limit=0`, `page='abc'` đều trả 200 kèm toàn bộ danh mục. Phần phân trang cùng họ với BUG-API-025 trên `/v1/sa/deals`, nhưng ở đây tệ hơn — `/sa/deals` ít nhất còn từ chối `limit=-1`, endpoint này không từ chối gì. Bước 1–2 pass.

#### PARTNER_API_PARTNER_PORTAL_012
**Mô tả test:** Đối trọng negative của _002 (own deal by id): một ghost / malformed deal id bị từ chối với code đúng. Tất cả case đều chạy (thu thập failure).
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:** (mỗi case = một GET /partner/portal/deals/{id})
1. Ghost id (đúng định dạng nhưng không tồn tại, 000000000000000000000000) → **404** Not Found, message "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Expected (tổng):** Id không tồn tại → 404; malformed id → 400; không bao giờ 5xx.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. Đáng chú ý: endpoint partner-portal này trả **404** đúng cho một ghost id — khác với các endpoint get-by-id phía SA vốn trả 400 (gap hệ thống tracked trong Bug_Tracker BUG-API-006…019). Test ghim đúng 404 để một regression sẽ bị bắt.

#### PARTNER_API_PARTNER_PORTAL_013
**Mô tả test:** Đối trọng negative của _003 (own certs): ba filter không hợp lệ, mỗi cái bị từ chối với 400 + một message rõ ràng (không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:** (mỗi case = một GET /partner/portal/certifications với một filter không hợp lệ)
1. Enum status sai ('bogus') → **400** 'status must be one of'.
2. Enum certificationType sai ('bogus') → **400** 'certificationType must be one of'.
3. limit quá max (999999) → **400** 'must not exceed'.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Expected (tổng):** Filter cert không hợp lệ bị từ chối với 400; không bao giờ 5xx.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED.

#### PARTNER_API_PARTNER_PORTAL_009
**Mô tả:** Partner đọc ba catalogue mà deal-registration wizard dùng: GET /sa-partners-api/v1/partner/portal/plans, GET .../plans/{id} và GET .../countries. Chứng minh envelope, rằng mọi dòng đều là bản PUBLISHED thuộc edition chuẩn, rằng khoá plan là duy nhất, và route chi tiết trả đúng plan mà list đã quảng cáo.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET catalogue.
   → Mong đợi: HTTP 200, `data` là list không rỗng.
2. Kiểm mọi dòng.
   → Mong đợi: có _id/planId/displayName/edition/billingCycle/currency/basePrice/status; `status` = `published`; `edition` thuộc (starter|pro|enterprise) — custom/bespoke bị service loại, nên một dòng ngoài tập này nghĩa là filter đã hỏng; không có key password/token/secret/credential.
3. Kiểm khoá trên toàn catalogue.
   → Mong đợi: `_id` duy nhất và `planId` duy nhất — picker không được phép hiện trùng.
4. GET .../plans/{planId} của dòng đầu, dùng slug `planId` của dòng đó (route là `plans/:planId`).
   → Mong đợi: cùng `_id`, và `planId`/`displayName`/`edition`/`billingCycle`/`currency` giống hệt dòng trong list; `status` vẫn `published`.
5. GET lookup quốc gia.
   → Mong đợi: ít nhất 200 dòng (~250 nước theo ISO 3166-1; ngắn hơn nghĩa là lookup bị cắt và partner không đăng ký deal được cho các thị trường thiếu); mỗi dòng có _id/name/alpha2Code/alpha3Code không rỗng; alpha2Code 2 ký tự, alpha3Code 3 ký tự; `_id` BẰNG alpha2Code vì picker submit `_id`; không trùng alpha2Code.
6. Search quốc gia với 'viet', 'VIET' và 'Viet'.
   → Mong đợi: mỗi lần trả ít nhất một dòng, mọi tên trả về đều chứa từ khoá không phân biệt hoa thường, và kết quả ngắn hơn danh sách đầy đủ.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Mong đợi (tổng thể):** catalogue chỉ lộ plan published thuộc edition chuẩn, route chi tiết trả chính xác.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED. Đo 2026-09-23: 3 plan, edition {starter, pro, enterprise}, tất cả `published`. Bước 2 là bước chịu lực — list này nuôi deal wizard, nên một plan chưa publish hoặc bespoke lọt vào là nó sẽ được chào cho partner. Cập nhật 2026-10-14: bước 4 trước đây tra plan bằng `_id`, khoá duy nhất BE nhận lúc đó (BUG-API-029). Nay BE tra theo slug `planId` như tài liệu và trả 404 cho `_id`, nên bước 4 fail cho tới khi đổi sang slug — đây là thay đổi phía test, không phải lỗi product.

#### PARTNER_API_PARTNER_PORTAL_010
**Mô tả:** Cặp negative của _009: khoá plan đúng như tài liệu, khoá không khớp gì, và khoá không phải id.
**Setup (điều kiện):** Session portal của partner Referral cố định (`PARTNER_REFERRAL_*`, đăng nhập một lần mỗi run, có 2FA; dùng chung với E2E referral nên ở đây CHỈ ĐỌC). BLOCKED khi chưa cấu hình tài khoản.
**Các bước:**
1. GET .../plans/{planId slug} bằng `planId` của một plan catalogue vừa trả về.
   → Mong đợi: HTTP 200 — route khai là `plans/:planId` và @ApiParam của nó ghi rõ là slug kebab-case.
2. GET .../plans/{ghost id}.
   → Mong đợi: HTTP 404 nêu rõ khoá không tìm thấy.
3. GET .../plans/{'not-a-plan', '%20', 'null'}.
   → Mong đợi: mỗi cái trả 4xx (400 hoặc 404), không bao giờ 200 và không bao giờ 5xx.
**Teardown:** không có — tài khoản dùng chung chỉ được đọc.
**Mong đợi (tổng thể):** khoá theo tài liệu thì resolve được, mọi khoá không hợp lệ đều bị từ chối.
**Ghi chú:** PASS 2026-11-02 trên partner Referral cố định — trước đó mỗi run tạo partner + user tạm, mà user mới giờ không đăng nhập được nếu chưa kích hoạt bằng link trong mail (flow KYB/KYC). Trước đây: PASSED (2026-10-14) — BUG-API-029 đã được sửa và close. Bước 1 giờ resolve được: `full-modules-ss` → 200. Bước 2: ghost key → 404 nêu tên. Bước 3: `not-a-plan` → 404, `%20` → 400, `null` → 404 — đều là 4xx, không có 200 hay 5xx, đúng điều bước này kiểm. Lịch sử: BE từng query `{ _id: planId }`, nên slug theo tài liệu trả 400 "Invalid id" còn `_id` thì 200; nay BE tra theo slug và `_id` trả 404. Nơi nào còn gọi route chi tiết bằng `_id` (theo ghi chú cũ, deal wizard từng làm vậy) sẽ hỏng sau bản sửa này — kiểm riêng ở phía UI.

#### PARTNER_API_PARTNER_PORTAL_014
**Mô tả:** Requirement 13.1: danh sách plan của portal (`GET /partner/portal/plans`) đúng bằng các plan published edition chuẩn trong catalog, và đăng ký deal trên plan draft hoặc archived bị từ chối.
**Setup (điều kiện):** Partner Referral cố định (`referral_portal`); từ catalog SA lấy các plan published edition chuẩn, một plan starter draft và một plan starter archived.
**Các bước:**
1. So danh sách của portal với catalog SA.
   → Kỳ vọng: cùng các `_id`.
2. Đăng ký deal trên plan starter draft.
   → Kỳ vọng: 4xx (404 "We couldn't find an available billing plan …").
3. Đăng ký deal trên plan starter archived.
   → Kỳ vọng: 4xx, cùng thông báo.
**Teardown:** deal lỡ được tạo sẽ bị reject (QA approver).
**Kỳ vọng tổng:** chỉ chọn được plan published edition chuẩn.
**Ghi chú:** PASSED 2026-11-04 (TC 2060914, run_20261104_154321). Bước negative 2–3 nằm trong TC; idempotency N/A (không có lần tạo nào thành công). Bổ sung cho PARTNER_API_PARTNER_PORTAL_009 (mọi plan được liệt kê đều published + edition chuẩn).
### API · SECURITY_COMPLIANCE

#### PARTNER_API_SECURITY_COMPLIANCE_001
**Mô tả test:** Mọi SA action ghi một audit entry đúng cấu trúc + có correlation: thực hiện một SA action mang reason sẽ tạo entry GET /v1/sa/audit-logs mang actor + action + reasoning + correlationId (+ tham chiếu resource), không lộ field nhạy cảm.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo partner (đối tượng action); build reason tier-change duy nhất.
**Các bước:**
1. Thực hiện SA action mang reason: đổi tier partner sang 'select' kèm reason.
   → Expected: HTTP 200; tier == 'select'.
2. Verify action đã ghi audit entry (GET /v1/sa/audit-logs, retry tối đa 3× cho eventual consistency).
   → Expected: một entry có action chứa "tier" tham chiếu partner này.
3. Verify entry mang các field governance.
   → Expected: actor (có type, vd 'sa-staff'); action (string non-empty); correlationId (UUID); reasoning được ghi (after.reason == reason đã gửi); resource.id tham chiếu partner; không có key password/token/secret.
**Teardown:** xóa partner cha.
**Expected (tổng):** Một SA action được audit đầy đủ — actor, action, reasoning, correlation ID — kèm tham chiếu resource và không lộ dữ liệu nhạy cảm.
**Ghi chú:** PASSED. Reasoning nằm trong `after.reason` với các action mang reason (tier change / deactivate / resolve). Không có negative invalid-input (đây là verify side-effect; negative query audit-log là AUDIT_LOG_005). Idempotency N/A (side-effect, không phải create). Bổ trợ DEAL_010 (event published) / ACCOUNT_MANAGEMENT_004 (decline reason audit-logged).

#### PARTNER_API_SECURITY_COMPLIANCE_002
**Mô tả test:** Data minimization của prospect: register deal kèm PII thừa (SSN, ngày sinh, national id, passport — field CreateDealDto không định nghĩa) thì KHÔNG được lưu.
**Chuẩn bị (điều kiện tiên quyết):** SA tạo partner; pick plan; build deal payload nhét PII thừa (prospectSsn, prospectDateOfBirth, prospectNationalId, prospectPassportNumber).
**Các bước:**
1. Register deal (kèm các field PII thừa).
   → Expected: accepted (HTTP 201, envelope statusCode 200) + id server cấp — BE nhận + strip (không reject).
2. Verify response KHÔNG lưu bất kỳ field PII thừa nào.
   → Expected: prospectSsn / prospectDateOfBirth / prospectNationalId / prospectPassportNumber vắng mặt trong deal lưu.
3. Verify GET follow-up xác nhận PII không được lưu.
   → Expected: GET /v1/sa/deals/{id} không trả các field đó.
**Teardown:** xóa partner cha.
**Expected (tổng):** PII thừa không được lưu (data minimization) — nhánh "not persisted" của "rejected or not persisted".
**Ghi chú:** PASSED. BE STRIP field lạ âm thầm (nhận 201, bỏ đi) thay vì reject 400 — cả hai đều thoả yêu cầu; nếu policy chặt hơn muốn 400 khi có field lạ thì confirm với BE. Security check này CHÍNH là kịch bản input thừa (không có negative riêng); happy-path register là _001 của DEAL_REGISTRATION_PIPELINE. Idempotency N/A.

#### PARTNER_API_SECURITY_COMPLIANCE_003
**Ghi chú (BLOCKED):** Data residency (lưu trữ khu vực UAE) là một thuộc tính infra/region không có API để xác nhận dữ liệu lưu ở đâu. Verify qua review infra/DB, không qua API.
### API · AUDIT_LOG

#### PARTNER_API_AUDIT_LOG_001
**Mô tả test:** SA list các entry audit log: GET /sa-partners-api/v1/sa/audit-logs trả về một audit trail paginated, filterable, well-formed.
**Các bước:**
1. GET audit-logs (page=1, limit=5).
   → Expected: HTTP 200, envelope {statusCode, data[], total, message}.
2. Kiểm tra pagination.
   → Expected: page size trả về ≤ limit.
3. Kiểm tra schema mỗi entry + không lộ field nhạy cảm.
   → Expected: có id/action/category/severity/createdAt với type đúng; actor/resource là object; không có key password/token/secret.
4. Lọc theo category (lấy từ entry đầu).
   → Expected: chỉ trả về entry của category đó.
**Expected (tổng):** Audit-log list trả về một envelope đúng, paginated, filterable với các entry well-formed, không nhạy cảm.
**Ghi chú:** PASSED — verified 2026-06-25. Read-only (không setup/cleanup, không phụ thuộc sa-plans).

#### PARTNER_API_AUDIT_LOG_002
**Mô tả test:** SA lấy KPI stats của audit-log: GET /sa-partners-api/v1/sa/audit-logs/stats trả về counter 24h + chain integrity.
**Các bước:**
1. GET audit-logs/stats.
   → Expected: HTTP 200, envelope {statusCode, data{}, message}.
2. Kiểm tra field KPI + type.
   → Expected: totalEvents24h/criticalEvents24h/warnings24h/uniqueActors24h là int không âm; chainIntegrityPct là một percentage 0..100.
3. Kiểm tra tính nhất quán nội bộ.
   → Expected: count critical/warnings/uniqueActors không bao giờ vượt totalEvents24h.
**Expected (tổng):** Endpoint stats trả về các KPI 24h well-typed, nhất quán nội bộ.
**Ghi chú:** PASSED — verified 2026-06-25. Read-only, không param (nên không có negative invalid-input), không phụ thuộc sa-plans.

#### PARTNER_API_AUDIT_LOG_003
**Mô tả test:** SA export audit log dưới dạng JSON hoặc CSV: GET /sa-partners-api/v1/sa/audit-logs/export trả về một file tải xuống được (cap ở 10000 row).
**Các bước:**
1. Export format=json.
   → Expected: 200, content-type application/json, body là một JSON array; ≤10000 row; mỗi row có _id/action/category/severity/createdAt.
2. Export format=csv.
   → Expected: 200, content-type text/csv, header row mang các cột audit.
3. Không có param format.
   → Expected: 200, default sang CSV.
**Expected (tổng):** Export audit-log trả về một file JSON hoặc CSV well-formed (default CSV), trong cap 10000 row.
**Ghi chú:** PASSED — verified 2026-06-25. format enum [csv, json], default csv. Không phụ thuộc sa-plans.

#### PARTNER_API_AUDIT_LOG_004
**Mô tả test:** SA lấy một entry audit-log đơn theo id: GET /sa-partners-api/v1/sa/audit-logs/{id} trả về full entry.
**Các bước:**
1. List với limit=1 để chọn một entry id thật.
   → Expected: một entry có một _id (skip nếu log rỗng).
2. GET audit-logs/{id}.
   → Expected: 200; data._id khớp; có action/category/severity/createdAt; actor/resource là object; không có key nhạy cảm.
**Expected (tổng):** Get-by-id trả về full entry well-formed, không lộ field nhạy cảm.
**Ghi chú:** PASSED — verified 2026-06-25. Read-only, không phụ thuộc sa-plans.

#### PARTNER_API_AUDIT_LOG_005
**Mô tả test:** Đối trọng negative của _001 (audit-log list): mười một input pagination/filter không hợp lệ mỗi cái bị từ chối với 400 (không bao giờ 5xx), cộng một range hợp lệ-nhưng-rỗng-về-logic được xử lý gracefully. Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/audit-logs với param đang test)
1. page=0 → **400** 'page must not be less than 1'.
2. page=-1 → **400** 'page must not be less than 1'.
3. limit=0 → **400** 'limit must not be less than 1'.
4. limit=-5 → **400** 'limit must not be less than 1'.
5. limit quá max (999999) → **400** 'limit must not be greater than 100'.
6. page không phải số ('abc') → **400** 'page must be an integer'.
7. severity không hợp lệ ('bogus') → **400** 'severity must be one of'.
8. category không hợp lệ ('bogus') → **400** 'category must be one of'.
9. actorType không hợp lệ ('bogus') → **400** 'actorType must be one of'.
10. dateFrom sai ('31-12-2026') → **400** 'dateFrom must be a valid ISO…'.
11. dateTo sai ('not-a-date') → **400** 'dateTo must be a valid ISO…'.
12. Range hợp lệ-nhưng-rỗng (dateFrom > dateTo) → xử lý gracefully (< 500; 200 rỗng, không phải error).
**Expected (tổng):** Mọi pagination/filter không hợp lệ → 400 (không bao giờ 5xx); một range rỗng hợp lệ trả về gracefully.
**Ghi chú:** PASSED. Enum: severity ∈ info/warning/critical; category ∈ SA_AUDIT_*; actorType ∈ sa-staff/impersonation/…

#### PARTNER_API_AUDIT_LOG_006
**Mô tả test:** Đối trọng negative của _003 (audit-log export): bảy input format/filter không hợp lệ, mỗi cái bị từ chối với 400 + một message rõ ràng (không bao giờ 5xx). Tất cả case đều chạy (thu thập failure).
**Các bước:** (mỗi case = một GET /v1/sa/audit-logs/export với param đang test)
1. format bogus ('bogus') → **400** 'format must be one of'.
2. severity không hợp lệ ('bogus') → **400** 'severity must be one of'.
3. category không hợp lệ ('bogus') → **400** 'category must be one of'.
4. actorType không hợp lệ ('bogus') → **400** 'actorType must be one of'.
5. retentionClass không hợp lệ ('bogus') → **400** 'retentionClass must be one of'.
6. dateFrom sai ('31-12-2026') → **400** 'dateFrom must be a valid ISO…'.
7. dateTo sai ('not-a-date') → **400** 'dateTo must be a valid ISO…'.
**Expected (tổng):** Mọi format/filter export không hợp lệ bị từ chối với 400 (không bao giờ 5xx).
**Ghi chú:** PASSED. retentionClass enum ∈ standard/extended/permanent; format enum ∈ csv/json.
#### PARTNER_API_AUDIT_LOG_007
**Mô tả test:** Negative của _004 (get audit entry theo id): id không hợp lệ bị từ chối (4xx, không bao giờ 5xx).
**Các bước:**
1. GET audit-logs/{ghost id}.
   → Expected: 404 'Audit log entry ... not found'.
2. GET audit-logs/{malformed id}.
   → Expected: 400 'Invalid id'.
**Expected (tổng):** Id không tồn tại → 404, malformed id → 400; không bao giờ 5xx.
**Ghi chú:** PASSED — verified 2026-06-25. Tự chứng minh (endpoint trả not-found), không cần setup, không phụ thuộc sa-plans.

### API · PLAN_CATALOG

Rule của requirement §13 (plan / catalog) trên catalog billing-plan của sa-plans-api. Chỉ đọc: automation không publish / archive plan edition chuẩn (trên staging dùng chung, việc đó thay plan live mà mọi partner đang đăng ký deal).

#### PARTNER_API_PLAN_CATALOG_001
**Mô tả:** Requirement 13.4 (Plan & Catalog Activation Rule), đã sửa theo PRD_CHANGES D7 (QA, 26/11/2026): mỗi edition chuẩn (starter, pro, enterprise) **trong mỗi quốc gia** có tối đa 1 plan published, trong catalog SA và trong danh sách portal đưa ra. Plan không có `country` tính là Global. Không kiểm plan Custom.
**Setup (điều kiện):** Token SA; phiên portal của partner Referral cố định.
**Các bước:**
1. `GET /sa-plans-api/v1/billing-plans?status=published` (mọi trang); đếm plan chuẩn theo (edition, country).
   → Kỳ vọng: ≤ 1 cho mỗi (edition, country); có ít nhất 1 plan chuẩn.
2. `GET /partner/portal/plans`; đếm plan chuẩn theo (edition, country) — country lấy từ catalog SA theo id plan.
   → Kỳ vọng: ≤ 1 mỗi (edition, country).
**Kỳ vọng tổng:** mỗi edition chuẩn trong mỗi quốc gia có 1 plan published.
**Ghi chú:** PASSED 04/11/2026 theo rule cũ (starter 1, pro 1, enterprise 1). FAILED 26/11/2026 theo rule cũ (starter 3: VN, AQ, Global) → đổi rule thành theo edition + quốc gia (D7) → PASSED 26/11/2026 (run_20261126_123812). Cố ý kiểm nhẹ (QA chốt 26/11/2026 — module plan không thuộc phạm vi QA): không test việc publish thêm plan thứ 2 và nửa Custom của 13.4.
### API · E2E_REFERRAL

Bản API của UI · E2E_REFERRAL (cùng số thứ tự). File: `tests/blazeup/e2e/partner/test_referral_api.py`. Gắn marker `e2e`.

#### PARTNER_API_E2E_REFERRAL_001
**Mô tả:** Partner Referral từ lúc SA tạo tới lần đăng nhập có 2FA của admin, qua API: tạo → duyệt → mời admin (chờ kích hoạt, link gửi qua mail) → đăng nhập lần đầu → enroll TOTP → lần đăng nhập sau đòi 2FA → đổi mật khẩu. Từ 2026-11-02 lần đăng nhập đầu cần link kích hoạt trong mail, nên bước 4–7 là test tay (ở đây BLOCKED).
**Setup (điều kiện):** QA approver (ADMIN2) dùng được (người tạo không tự duyệt partner của mình); nếu không thì BLOCKED.
**Các bước:**
1. `POST /v1/sa/partners` với `type: referral`.
   → Kỳ vọng: có partner id; `status` pending; `type` referral; `tier` registered; mời user vào lúc này → 409 (member chỉ vào được partner active).
2. QA approver duyệt; `GET /v1/sa/partners/:id`.
   → Kỳ vọng: `status` active.
3. `POST /v1/sa/partner-users` (invite) với `role: admin` → chờ kích hoạt, link gửi qua mail.
   → Kỳ vọng: `role` admin; `status` của user là pending_activation; `activationEmailSent` true; có `invitationExpiresAt`; không trả mật khẩu; đăng nhập trước khi kích hoạt bị từ chối (4xx).
4. `POST /v1/partner/auth/login` bằng temp password; `GET /v1/partner/auth/me`.
   → Kỳ vọng: 200 có `accessToken` (chưa có 2FA); `/me` → `partnerId` = partner mới, `role` admin, `type` referral, `tier` registered, `mfaEnrolled` false.
5. `POST /v1/partner/auth/mfa/setup {method: totp}`; `POST /v1/partner/auth/mfa/totp/enroll` với mã sai, rồi mã hiện tại.
   → Kỳ vọng: setup trả `secret` + `uri`; mã sai → 400; mã đúng → 2xx (204); `/me` → `mfaEnrolled` true, `mfaMethods` ["totp"].
6. Đăng nhập lại; `POST /v1/partner/auth/mfa/verify` với mã sai, rồi mã hiện tại (cửa sổ 30 giây mới).
   → Kỳ vọng: login → `mfaRequired` true, `method` totp, có `challengeToken`, không có `accessToken`; mã sai → 401; mã đúng → 200 có `accessToken`.
7. `POST /v1/partner/auth/change-password` (temp → mới); đăng nhập bằng từng mật khẩu.
   → Kỳ vọng: 2xx (204); temp password bị từ chối (4xx); mật khẩu mới được chấp nhận (trả về challenge 2FA).
**Teardown:** xoá partner (soft delete).
**Kỳ vọng tổng:** admin partner mới đăng nhập được, enroll được TOTP, và từ đó chỉ đăng nhập được khi có yếu tố thứ hai.
**Ghi chú:** **Đổi flow 2026-11-02 (onboarding KYB/KYC, dev):** tạo partner (pending) → mail thông báo → SA duyệt (active) → chỉ khi đó mới mời member được (mời vào partner pending = 409) → mỗi member ở `pending_activation` và tự kích hoạt bằng link một lần trong mail (72 giờ). Token chỉ có trong hộp mail nên lần đăng nhập đầu của member mới là TEST TAY; bước 4–7 báo BLOCKED cho tới lúc đó (bước 1–3 vẫn chạy). Trước đây: PASS 2026-10-26 (lần chạy đầu). API cho admin chưa enroll đăng nhập (bước 4) — việc bắt buộc là do UI portal làm (TC tương ứng). Không assert việc backend có nên từ chối hay không: chính sách MFA vẫn đang mở (OQ-14). UI tương ứng: PARTNER_UI_E2E_REFERRAL_001. Đổi tên 2026-11-06 (tách E2E theo loại partner): trước là PARTNER_API_E2E_PARTNER_ONBOARDING_003, TC 2061703 — nay là TC 2061701. Chạy 2026-11-07 (run_20261107_223628): bước 1–3 PASS, BLOCKED ở bước 4 đúng như dự kiến (kích hoạt qua mail).

#### PARTNER_API_E2E_REFERRAL_002
**Mô tả:** Hành trình Referral qua API trên partner Referral cố định (`PARTNER_REFERRAL_*`): đăng ký trên portal (deal type Referral) → SA duyệt → won → test CHỜ provisioning chuyển `awaited` → `resolved` → attribution, My Clients và dashboard → 1 lần client thanh toán sinh ĐÚNG 1 commission (rate × số tiền) → QA approver duyệt → SA mark paid → portal của partner thấy đã trả. Mỗi run dùng deal mới của chính nó — khác COMMISSIONS_PAYOUTS_025 (mượn deal won có sẵn để khỏi chờ).
**Setup (điều kiện):** Phiên API portal bằng tài khoản Referral (+ TOTP); `partner.type` phải là `referral` (nếu không → BLOCKED: sai tài khoản). Token SA + QA approver (ADMIN2). Có `SA_INTERNAL_API_KEY` (công cụ thanh toán chỉ nhận `x-api-key` nội bộ) — thiếu thì BLOCKED. Plan là plan đầu tiên portal đưa ra (`GET /portal/plans`); currency của deal theo plan. Data prospect lấy từ `config/blazeup/config.yaml` → `e2e.deal` (estimated và actual ACV 1200, đơn vị nguyên theo currency plan — `PRD_CHANGES_vi.md` D2); tenant admin lấy từ `PROVISION_ADMIN_*` (.env). Mốc ban đầu: dashboard của partner (`pipeline`, `deals`, `clients`, `tier.arrCents`, `performance`).
**Các bước:**
1. Partner đăng ký deal Referral trên API portal.
   → Expected: có deal id; status `registered`; `dealType` = `referral`; `prospectName` và `estimatedAcvCents` trả về đúng.
2. Deal nằm trong pipeline của partner (deal + dashboard).
   → Expected: deal trên portal `registered`; `convertedAcvCents` (USD) > 0; `pipeline.openCount` +1; `pipeline.openEstimatedAcvCents` + `convertedAcvCents` của deal (±1).
3. SA duyệt deal (QA approver).
   → Expected: status phía SA `approved`; phía portal `approved`.
4. SA mark won deal.
   → Expected: status `won`; ngay sau khi won `provisioningState` = `awaited` và `goLiveAt` trống; `actualAcvCents` đúng số đã gửi.
5. Chờ provisioning chuyển `awaited` → `resolved` (`GET /v1/sa/deals/{id}` mỗi 30 giây, tối đa 100 phút); sau đó partner đăng nhập lại API portal (token portal sống < 1 giờ).
   → Expected: `provisioningState` = `resolved`; có `wonTenantId`, `goLiveAt` và `commissionRate`. Log ghi từng lần đổi trạng thái và số phút đã chờ.
6. Tenant được attribution cho partner (sổ SA + My Clients).
   → Expected: có attribution với tenant, deal, status `active`, currency của deal, `arrCents` = ACV won; danh sách client trên portal có tenant.
7. Dashboard của partner phản ánh deal won.
   → Expected: `pipeline.openCount` về lại mốc; `deals.won` +1; `clients.activeTotal` +1; `tier.arrCents` + ACV won.
8. Provisioning xuất bill cho tenant.
   → Expected: tenant có ≥ 1 invoice (`GET /sa-tenants-api/tenants/{id}/invoices`).
9. 1 lần client thanh toán 1,200 USD trên tenant (`POST /v1/sa/admin/test-payment-event`, `amountMinorUnits` 120000, invoice `qa-e2e-inv-<token>`).
   → Expected: 200; ĐÚNG 1 dòng commission cho invoice: status `accrued`, `partnerId` của partner, currency USD, `basisCents` 1200, `rate` = `commissionRate` của deal, `grossAmountCents` = round(1200 × rate).
10. QA approver duyệt commission (chain của commission ghim QA approver).
   → Expected: 2xx; status `approved`.
11. SA mark paid kèm mã thanh toán; partner đọc sổ commission của mình.
   → Expected: 2xx; status `paid`, `paymentRef` = mã đã gửi; sổ portal (status=paid) có dòng này với cùng số net; `totalPaidCents` trên portal tăng đúng số net đó.
**Teardown:** thành công thì không xoá gì — deal, tenant và commission giữ lại trên staging (log có `KEPT on staging (referral): …`). Run dừng trước Won thì reject (registered) hoặc mark lost (approved) deal.
**Expected (tổng):** deal của partner Referral đi từ đăng ký tới commission đã trả, và mọi con số phía partner thay đổi đúng bằng deal đó.
**Ghi chú:** Dựng lại 2026-11-06 (tách E2E theo loại partner; trước là PARTNER_API_E2E_DEAL_LIFECYCLE_002, giữ TC id 2061702): bước 5 CHỜ provisioning (19–72 phút trên staging, 2026-11-02..16 — BUG-API-060) thay vì fail sau 90 giây; nhánh commission tách thành bước 9–11 và chạy được nhờ `SA_INTERNAL_API_KEY`. Bước 8 soft-collect để thiếu invoice (BUG-API-059: API invoice phía SA trả 404) không chặn nhánh commission. **Chạy 2026-11-16** (run_20261116_102151): FAILED chỉ ở bước 8 — API invoice phía SA trả 404 (BUG-API-059, soft-collect); mọi bước còn lại PASS, kể cả nhánh commission: provisioning resolved sau 71,7 phút, lần thanh toán sinh commission `6afa87d33bc34d6a4b2815c5`, QA approver duyệt, SA mark paid và portal hiện đã trả (deal `6afa76da3bc34d6a4b2804fe` → tenant `000445`). Các lần trước: 2026-11-06 dừng tay ở phút 39 khi còn `awaited` (deal resolved ở phút 48,2); 2026-11-07 (1) bước 6 → 401 "Invalid or expired access token": token portal sống < 1 giờ, hết hạn trong 58 phút chờ — từ đó partner đăng nhập lại ngay sau bước 5 (token SA sống 24 giờ); 2026-11-07 (2) (run_20261107_223628, resolved sau 55,2 phút) bước 7 `tier.arrCents` không tăng chút nào với deal INR (tier tính bằng USD) — ngày 2026-11-16 thì tăng đúng bằng ACV won, nên chưa rõ nguyên nhân (chưa log); sau đó bước 8 ném lỗi thay vì soft-fail (đã sửa: kiểm status code). Ngưỡng chờ nâng 45 → 75 → 100 phút vì độ trễ tăng dần (19–32 phút ngày 02–04/11, 48–58 phút ngày 06–07/11, 72 phút ngày 16/11 — BUG-API-060). UI tương ứng: PARTNER_UI_E2E_REFERRAL_002.

### API · E2E_RESELLER

Bản API của UI · E2E_RESELLER — giữ nguyên như cũ (chỉ đổi tên, 2026-11-06) cho tới khi dev làm lại xong flow Reseller. File: `tests/blazeup/e2e/partner/test_reseller_api.py`. Gắn marker `e2e`.

#### PARTNER_API_E2E_RESELLER_001
**Mô tả:** Hành trình Reseller qua API trên partner Channel cố định (`PARTNER_CHANNEL_EMAIL`): đăng ký trên portal với deal type do loại partner quyết định (Reseller) → SA duyệt → won (tenant provision + attribution) → dashboard / My Clients của partner phản ánh → bill → payment → commission → paid. Mọi check so các giá trị API với nhau (dashboard với deal, attribution với win). Code dùng chung: `tests/blazeup/e2e/partner/test_reseller_api.py` (`_api_journey`). Gắn marker `e2e`: chỉ chạy khi gọi riêng.
**Setup (điều kiện):** Phiên API portal bằng tài khoản (+ TOTP); `partner.type` phải là `channel` (nếu không → BLOCKED: sai tài khoản). Token SA + QA approver (ADMIN2). Plan là plan đầu tiên mà chính portal đưa ra (`GET /portal/plans`) — currency của deal theo plan. Data prospect lấy từ `config/blazeup/config.yaml` → `e2e.deal` (estimated và actual ACV 1200, gửi theo đơn vị nguyên của currency plan — `PRD_CHANGES_vi.md` D2); tenant admin lấy từ `PROVISION_ADMIN_*` (.env), email plus-address theo run. Mốc ban đầu: dashboard của partner (`pipeline`, `deals`, `clients`, `tier.arrCents`, `performance`).
**Các bước:**
1. Partner đăng ký deal qua API portal, với deal type do loại partner quyết định.
   → Kỳ vọng: có deal id; status `registered`; `dealType` = `reseller`; `prospectName` và `estimatedAcvCents` trả đúng; ghi lại currency.
2. Deal nằm trong pipeline của partner (danh sách deal + dashboard).
   → Kỳ vọng: deal trên portal là `registered`; `convertedAcvCents` (USD) > 0; `pipeline.openCount` +1; `pipeline.openEstimatedAcvCents` + `convertedAcvCents` của deal (±1 cent: dashboard cộng các giá trị quy đổi chưa làm tròn); `performance.dealsCount` +1.
3. SA duyệt deal (QA approver).
   → Kỳ vọng: status phía SA `approved`; status phía portal `approved`.
4. SA mark won.
   → Kỳ vọng: status `won`; có `wonTenantId`; `provisioningState='resolved'` (poll ≤ 90 s — ngay sau win đọc ra `awaited`); `actualAcvCents` đúng như gửi.
5. Tenant được gắn cho partner (ledger SA + My Clients).
   → Kỳ vọng: có attribution với `clientTenantId` = tenant, `dealId` = deal, status `active`, `currency` = currency của deal, `arrCents` = ACV won (`actualAcvCents`, không quy đổi); danh sách client của portal có tenant.
6. Dashboard của partner phản ánh deal won.
   → Kỳ vọng: `pipeline.openCount` / `openEstimatedAcvCents` về lại mốc ban đầu; `deals.won` +1; `clients.activeTotal` +1; `tier.arrCents` + ACV won.
7. Provision xong thì tenant có bill.
   → Kỳ vọng: tenant có ≥ 1 invoice (`GET /sa-tenants-api/tenants/{id}/invoices`); ghi lại status billing-tenant.
8. Payment → commission sinh ra → SA approve → mark paid → portal hiện đã trả.
   → Kỳ vọng: payment event được nhận; có dòng commission cho deal; SA approve + mark-paid trả 201; `totalPaidCents` trên portal tăng đúng bằng số commission.
**Teardown:** không có khi pass — deal và tenant giữ lại trên staging (log in `KEPT on staging (Reseller): deal … → tenant …`). Run dừng trước Won thì deal bị reject.
**Kỳ vọng tổng:** deal của partner đi từ đăng ký đến commission đã trả, và mọi tổng số phía partner thay đổi đúng bằng deal đó.
**Ghi chú:** Chỉ đổi tên 2026-11-06 (tách E2E theo loại partner; trước là PARTNER_API_E2E_DEAL_LIFECYCLE_001, TC 2061701 — nay là TC 2061901); giữ nguyên như cũ tới khi dev làm lại xong flow Reseller, chưa chạy lại. **Chạy 2026-11-04** (run_20261104_153318, sau khi sửa theo D2): FAILED, nhưng vì 2 nguyên nhân mới, trước các bước D2 — Channel (_001): đăng ký → 403 "The partner is not enabled to register reseller deals." (`capability_required`; capability reseller-qualification mới, chưa bật cho partner Channel dùng chung); Referral (_002): provisioning đứng ở `awaited` (> 5 phút, không có `provisioningError`), nên tenant không lên My Clients. Bước 4 của API _002 lưu `actualAcvCents` 1200 (đúng phần sửa D2). Sửa 2026-11-03: số tiền là đơn vị nguyên theo currency của plan, không quy đổi (quyết định team, `PRD_CHANGES_vi.md` D2) — ACV gửi 1200 (trước gửi 120000 "cent"); bước 5 kỳ vọng attribution theo currency của deal với `arrCents` = ACV won; bước 6 kỳ vọng `tier.arrCents` + ACV won. BUG-API-055 / 056 không phải bug. Chưa chạy lại sau khi sửa. Lần chạy trước 2026-10-26 (deal `6adecc7945ad682428b6ddd8` → tenant `000399`): bước 1–4 PASS. FAIL ở — (a) bước 5: attribution lưu số đơn vị nhỏ của INR thành USD (`arrCents` 120000, `currency` USD) trong khi ACV won là ₹1,200 ≈ $12.63 (1263 cent) — **BUG-API-055**; (b) bước 6: `tier.arrCents` tăng đúng 120000 đó, nên T12M ARR nhảy thêm $1,200 — **BUG-API-056**; (c) bước 7: tenant mới không có invoice nào — **BUG-API-057**. Bước 8 BLOCKED: `POST /v1/sa/admin/test-payment-event` ("[TEMPORARY TEST TOOL]") trả 403 "This api only for backend communication" với token SA, và không có cách kích payment nào khác. Thay đổi 2026-10-26: deal được đăng ký với deal type do loại partner quyết định (trước đây luôn gửi `referral`, và API vẫn nhận dù partner là Channel); bước 2 cho phép lệch ±1 cent do làm tròn khi quy đổi. Data: portal chỉ có plan INR nên deal là INR. UI tương ứng: PARTNER_UI_E2E_RESELLER_001.

