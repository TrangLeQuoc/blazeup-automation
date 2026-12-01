# Partner Platform — Test Plan (Automation)

> Generated from the test plan. NOT_STARTED test cases show the name only; BLOCKED show the block reason; PASSED/FAILED show full description, steps (with expected per step), overall expected, and notes.

## 0. Candidate MISSING test cases (Figma design exists, no plan TC)

These SA-side partner-management workflows have a "Ready for dev" Figma design (`design_partner/…`, `[PN…]`) but **no corresponding TC yet**. Suggested to add to the plan, then automate once the UI is deployed.

> Previously-listed candidates are now **documented TCs** and have been removed from this list: PN002 → `SA_PARTNER_MODULE_013`, PN014 → `_014`, PN015 → `_015`, PN016 → `_016`, PN004 → `_017`, PN005 → `_018`, PN027 (request-info) → `_019`, PN013 (clawback) → `COMMISSIONS_010`.

| Design | Suggested TC |
|---|---|
| PN011 Mark deal Won → trigger commission calc | SA mark-won (UI) [+ API commission-calc] |
| PN019 Mark deal Lost | SA mark-lost (UI) |
| PN027 Review custom plan request | SA review/respond custom-plan request |
| PN028 Propose co-sell split override (ACV > $100K) | SA co-sell split override |

## 1. UI

### UI · COMMISSIONS

#### PARTNER_UI_COMMISSIONS_001
**Test Description:** The commission projection in the register wizard updates live as the deal value changes (PRD §4.4). The ACV is not typed directly on this build — it is plan price × granted seats — so the value is changed through the seats. No submit, no deal created.
**Setup (precondition):** Shared partner; open the wizard, complete step 1, pick the first plan.
**Test Steps:**
1. 10 seats → the projection = rate × Estimated ACV.
   → Expected: step 2 shows Estimated ACV, "Rate (<tier>) n%" (+ "Bonus program n%" when the tier has one) and "Projected commission (Total rate x Estimated ACV)" = (rate + bonus) × ACV.
2. 20 seats → ACV doubles and the projection follows, without leaving the step.
   → Expected: Estimated ACV ×2; projected commission = rate × the new ACV; still "Step 2 of 3".
**Expected (overall):** the partner sees the commission the deal would earn, recomputed as the value changes.
**Note:** PASSED 2026-11-04 (TC 12060301). Step 2 now prints a "Bonus program n%" line under the rate (Advanced: 15% + 3%) and the projection uses the TOTAL (18% × ₹24,000 = ₹4,320); the TC read only the 15% and expected ₹3,600 on 2026-11-03. PASSED 2026-10-23 (TC 12060301: ₹24,000 → ₹48,000 at Rate 10% · Registered, projection ₹2,400 → ₹4,800). Re-scoped from BLOCKED (2026-07-27: no rate configured then; the rate now shows). Negative: N/A — seats is the only value input.
#### PARTNER_UI_COMMISSIONS_002
**Test Description:** Open the Commissions page and confirm the earned/pending/paid summary totals + ledger status tabs render. Read-only: works with an empty ledger (amounts may be $0) — verifies the page structure, not specific data.
**Setup (precondition):** Log in as the channel-partner user; open `/commissions` via the shell and wait for the "Commissions" READY_MARKER; let the data settle.
**Test Steps:**
1. The 4 summary totals render, each with a $ amount.
   → Expected: **Earned YTD**, **Pending**, **Paid YTD**, **Clawback amount** cards each show a $ value (e.g. $0.00 USD on an empty ledger). (Relabelled in the 2026-10-22 redesign; was Pending Payout / Paid YTD / Total Earned / Clawback Risk.)
2. All ledger status tabs are visible.
   → Expected: **All / Earned / Pending / Approved / Paid / Disputed / Clawback** tabs render.
**Expected (overall):** The Commissions page renders its summary totals + all ledger tabs (independent of how many commissions exist).
**Note:** PASSED — verified 2026-07-28 (TC 12060302). First COMMISSIONS content test — establishes the `CommissionsPage` page-object (summary cards, ledger tabs). Empty ledger shows "No commissions yet" (partner has no won deals). Negative counterpart: N/A — read-only view. Idempotency: N/A — read-only.
#### PARTNER_UI_COMMISSIONS_003
**Test Description:** A paid commission carries its whole trace from deal close to payment. The ledger opens no detail view (probed 2026-11-16), so the trace IS the row: applied deal, base × rate = amount, payout date, approver and clawback expiry — and the applied deal is a Won deal on the Deals page. Displayed values are checked against each other, never against BE fields.
**Setup (precondition):** The fixed Referral partner (`PARTNER_REFERRAL_*`) on Commissions → Paid (BLOCKED when it has no PAID commission). Read-only.
**Test Steps:**
1. Read the first Paid row.
   → Expected: COMMISSION, APPLIED DEAL, TYPE, AMOUNT, PAYOUT DATE, RATE, BASE, CLAWBACK EXPIRY, APPROVED BY, STATUS all filled (none "—"); STATUS PAID.
2. Compare AMOUNT with BASE × RATE.
   → Expected: equal (to the cent), one currency.
3. Compare the dates.
   → Expected: CLAWBACK EXPIRY is after PAYOUT DATE.
4. Look for row actions.
   → Expected: no ⋮ on a paid commission.
5. Open the Accrued tab and read its first row.
   → Expected: PAYOUT DATE "—" and APPROVED BY "—" (not paid, not approved yet); not applicable when there is no accrued row.
6. Deals → Won: find the APPLIED DEAL's code.
   → Expected: the deal is listed with STATUS WON.
**Teardown:** none — read only.
**Expected (overall):** from the ledger alone a partner can trace a paid commission back to its won deal and check its maths.
**Note:** PASS 2026-11-16 (TC 12060303; C#… on D#76C05: $1,200 × 12% = $144, paid 5 Nov 2026, clawback until 3 Feb 2027). Was BLOCKED while the ledger was empty (until early November); the Referral partner now holds paid rows (E2E_REFERRAL_002 and the commission TCs leave them). After a tab switch the list re-fetches — the TC waits for the first row's STATUS to match the tab.
#### PARTNER_UI_COMMISSIONS_004 — BLOCKED (no ledger data)
**Intent:** Submit a commission dispute from a single text field on a commission row.
**Block reason:** Same as _003 — no commission rows to dispute (empty ledger). **v1: a disputable row is an `ACCRUED` row created by a `payment.succeeded` accrual** (not a Won deal). **Unblock:** `COMMISSION_ACCRUAL_ENABLED=true` + WON referral/co-sell deal + payment-succeeded event → an accrued row to dispute.
#### PARTNER_UI_COMMISSIONS_005 — BLOCKED (no ledger data)
**Intent:** Submit a product-failure waiver request with evidence linked to a commission/clawback row.
**Block reason (v1 — feature not built):** The **product-failure waiver path is NOT in v1** (LLD `commission-recurring-accrual` §12: waiver/`clawback_waiver_credit` belong to the not-yet-built payout phase; the adjustment `reason` enum has only `clawback|refund|manual`). Separately the ledger is empty. → Stays BLOCKED on the waiver feature, not just on data. **Unblock:** BE ships the waiver path AND an accrued/clawed-back row exists (accrual flow, see _003).
#### PARTNER_UI_COMMISSIONS_006 — BLOCKED (UI + data not available) — Security
**Intent:** Approve a commission payout **> $10K** — two-eye approval is enforced (one person cannot approve a large payout alone).
**Block reason:** Needs (a) a payout > $10K pending approval — which requires a Won deal → commission → payout (empty ledger, blocked as _003), and (b) the two-eye approval UI (SA-side, design PN012) which is **not deployed** on staging. Unblock when both the payout data + the two-eye approval UI exist.
#### PARTNER_UI_COMMISSIONS_007 — BLOCKED (SA-side config UI not deployed)
**Where:** per the Figma design (PN021) the clawback **policy/waiver** is **SA-side** — stgsa → Partners → Commission → Commission configuration → **Clawback settings** + a **Waiver Review Queue** (not the partner-portal Commissions page). Design ready-for-dev.
**Intent:** Display Clawback notification — policy terms and the product-failure waiver path are visible (sensitive details masked).
**Block reason:** The SA Commission **configuration** view (which holds Clawback settings + the Waiver Review Queue) is **not deployed on staging** (re-verified 2026-07-30, same finding as _009/_010: no "View configuration" entry on `/partners/commissions`, config routes 404). An earlier note here checked the partner-portal `/commissions` (its "Clawback" tab only filters the empty ledger) — the actual clawback-policy/waiver experience is SA-side per PN021. Unblock when FE deploys the Commission configuration view.
#### PARTNER_UI_COMMISSIONS_008 — BLOCKED (Blazey AI feature)
**Intent:** Ask the Blazey AI assistant a commission question → get a context-aware answer (correct deal/tier/rate for this partner, without exposing other partners) with an actionable next step.
**Block reason:** Depends on the **Blazey AI assistant** (deferred AI feature) + real commission context data. The assistant is not available/testable on the current build, and the ledger is empty (no commission context). Unblock when Blazey ships + commission data exists.
#### PARTNER_UI_COMMISSIONS_009 — BLOCKED (UI not located) — Security
**Intent:** Edit payout / banking details by region → only the correct region-appropriate payment methods are offered; sensitive details are masked.
**Block reason:** No payout/banking-details edit UI found on the partner build — `/commissions` is a read-only ledger; a payout-details/settings screen (per region) was not located. Needs the payout-details UI + region fixtures. Unblock when the payout-details screen is available.
#### PARTNER_UI_COMMISSIONS_010
**Test Description:** What the partner sees once a commission is clawed back: the row reads CLAWBACK, still shows what was clawed back, offers no action, and is no longer listed as Paid. Automation cannot cause the plan's trigger (a client churning early); the SA-side clawback itself is covered by PARTNER_UI_SA_PARTNER_MODULE_030.
**Setup (precondition):** The fixed Referral partner on Commissions → Clawback (BLOCKED when Clawback (0)). Read-only.
**Test Steps:**
1. Clawback (N) → list every row (all pages).
   → Expected: N rows; every STATUS on page 1 is CLAWBACK.
2. Read each clawback row.
   → Expected: AMOUNT, BASE, RATE, PAYOUT DATE and APPROVED BY filled (it had been paid before the clawback).
3. Look for row actions.
   → Expected: no ⋮ — a clawed-back commission cannot be disputed.
4. Paid tab → list every code.
   → Expected: none of the clawback codes is listed as Paid.
**Teardown:** none — read only.
**Expected (overall):** a clawback is visible to the partner as a closed CLAWBACK row, separate from paid commissions.
**Note:** PASS 2026-11-16 (TC 12060310, 5 clawback rows). Was BLOCKED (no commission data + no clawback UI); since early November SA can claw back a paid commission (SA_PARTNER_MODULE_030) and the Referral partner holds clawback rows. Not asserted: the "Clawback amount" card — it shows the clawback EXPOSURE (paid commissions still inside their window, = Paid YTD), not the sum of clawed-back rows; COMMISSIONS_013 checks the cards against the API.
#### PARTNER_UI_COMMISSIONS_011 — BLOCKED (needs reseller partner + Won reseller deal)
**Intent:** For a Won **reseller** deal, the commission shows the configured **reseller rate** (not the referral/co-sell rate), clearly labelled as reseller commission.
**Block reason (SUPERSEDED by v1 — reseller has no commission row):** **v1 excludes reseller from accrual** — `ACCRUABLE_DEAL_TYPES = {REFERRAL, CO_SELL}`, reseller is the margin model (LLD `commission-recurring-accrual` §7). So a reseller deal produces **no commission row at all**, and there is no "reseller commission rate" shown in the ledger to verify. → This TC's premise no longer holds; either DROP, or re-scope to the API assertion in `COMMISSIONS_PAYOUTS_011` ("reseller WON + payment → no ACCRUED row"). Reseller economics = margin at invoice, outside the accrual ledger.
#### PARTNER_UI_COMMISSIONS_012 — BLOCKED (needs reseller partner + Won reseller deal)
**Intent:** On reseller-deal close, an invoice is generated **for the partner entity** (not the end-client); amount = reseller rate × deal value; no end-client billing details are exposed.
**Block reason (out of v1 accrual scope):** This is reseller **invoicing/billing**, not the commission-accrual engine (which excludes reseller — see _011). v1 `commission-recurring-accrual` does not cover reseller invoice generation, and no invoice/billing UI is on the partner build. → Not addressable via the accrual flow; keep BLOCKED on the reseller invoice/billing feature (separate from commission accrual). Payout/billing pipeline is explicitly not-yet-built (LLD §12).
#### PARTNER_UI_COMMISSIONS_013
**Test Description:** Each summary card on /commissions shows its own field of `GET …/partner/portal/commissions/summary`: Earned YTD ↔ earnedYtdCents, Pending ↔ totalPendingCents, Paid YTD ↔ totalPaidCents, Clawback amount ↔ clawbackExposureCents.
**Setup (precondition):** The channel partner opens /commissions; the summary response it loads is captured.
**Test Steps:**
1. Earned YTD / Pending / Paid YTD / Clawback = the API fields.
   → Expected: each card's amount equals its field.
**Expected (overall):** the cards show what the ledger says.
**Note:** PASSED 2026-10-30 (TC 12060313) — 34 / 34 / 0 / 0. Units: the "*Cents" fields hold WHOLE units on staging (a commission row reads `acvCents` 480 next to `gatewayAmountMinorUnits` 48000 — the BUG-UI-030 family) and the cards print them as dollars; the TC accepts the field value OR value / 100, so it checks WHICH value each card shows and stays right once the BE stores real cents.
#### PARTNER_UI_COMMISSIONS_014
**Test Description:** Every status tab's count equals `GET …/partner/portal/commissions/stats`, and opening a tab lists only commissions of that status (an empty tab lists nothing).
**Setup (precondition):** The channel partner opens /commissions; the stats response it loads is captured.
**Test Steps:**
1. Every tab's (N) equals …/commissions/stats.
   → Expected: All = total; Earned / Accrued / Pending / Approved / Paid / Disputed / Clawback = byStatus earned / accrued / pending_approval / approved / paid / disputed / clawback.
2. Each tab lists exactly its commissions, all of that status.
   → Expected: per tab, the listed count = its (N) and every row's STATUS is that status.
**Expected (overall):** the tabs count and filter the ledger correctly.
**Note:** PASSED 2026-11-27 (run_20261127_173109) after an automation fix: the table keeps the previous tab's rows for ~0.6 s after a tab click, so step 2 now waits for the tab's own rows (`wait_tab_rows`) before reading them — the 2026-11-26 failure ("Disputed shows PAID") was that stale read, not a product defect. Earlier: PASSED 2026-10-30 (TC 12060314) — 1 commission (ACCRUED); every other tab empty.
#### PARTNER_UI_COMMISSIONS_015
**Test Description:** A commission's ⋮ → Dispute opens "Raise a Dispute" for that commission's amount; the Reason is required (Submit Dispute stays disabled while it is empty or blank) and capped at 2000 characters; Cancel closes it without sending anything. NEVER submitted: the shared partner has one real commission, and a dispute would move it out of ACCRUED for every other test.
**Setup (precondition):** The channel partner on /commissions with ≥ 1 commission (BLOCKED otherwise); the first row's STATUS / AMOUNT and the Disputed (N) are read; every write request is recorded from here on.
**Test Steps:**
1. The row's ⋮ menu offers Dispute.
   → Expected: "Dispute" in the menu.
2. Dispute opens 'Raise a Dispute' for that amount, reason empty.
   → Expected: "Disputing commission of <the row's AMOUNT>"; counter 0/2000; Submit Dispute disabled.
3. A blank (spaces-only) reason does not enable Submit.
   → Expected: Submit Dispute still disabled.
4. The reason is capped at 2000 characters.
   → Expected: typing 2001 characters keeps 2000; counter 2000/2000.
5. Cancel → nothing sent, the commission is unchanged.
   → Expected: the dialog closes; no write request; STATUS and Disputed (N) as before.
**Expected (overall):** the dispute dialog is accurate and guarded, and cancelling it changes nothing.
**Note:** PASSED 2026-11-27 after an automation fix: the steps now use the first row that HAS a ⋮ menu (Disputed and Paid rows have none) — on 2026-11-26 row 0 was C#3D9AB Disputed $34 while the ⋮ opened was C#04855 Accrued $48, so "$48 ≠ $34" compared two different commissions. Earlier: BLOCKED 2026-11-04 (TC 12060315): the shared partner's only commission is already DISPUTED (not by this TC — it never submits) and a disputed row has no ⋮ menu, so there is nothing to open a dispute on. Needs an ACCRUED commission on the shared partner. PASSED 2026-10-30 (TC 12060315) — commission C#3D9AB ACCRUED $34; menu = Dispute only. Submitting a dispute (and the SA side resolving it) needs a throwaway commission — not covered.
#### PARTNER_UI_COMMISSIONS_016
**Test Description:** Group By Status / Type on Commissions keeps every commission and puts equal values next to each other (no group headers), written to the URL (`?group=status|commissionType`); None returns to the plain list.
**Setup (precondition):** The channel partner on /commissions with ≥ 1 commission (BLOCKED otherwise).
**Test Steps:**
1. Group By Status.
   → Expected: `?group=status`; every commission listed; STATUS forms blocks.
2. Group By Type.
   → Expected: `?group=commissionType`; every commission listed; TYPE forms blocks.
3. Group By None → back to the plain list.
   → Expected: no `?group=`; every commission listed.
**Expected (overall):** grouping reorders, never filters.
**Note:** PASSED 2026-11-01 (TC 12060316) — 1 commission (ACCRUED, Referral): the check is thin until the ledger holds more.

#### PARTNER_UI_COMMISSIONS_017
**Test Description:** The Referral partner disputes its own commission on the portal (⋮ → Dispute → reason → Submit Dispute) → the commission is DISPUTED and its row has no ⋮ menu any more. The submitting twin of _015, which never submits.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal`: an EXISTING won Referral deal of the fixed Referral partner (rules as API _025; none → BLOCKED). The commission is accrued for THIS run through the API (one simulated 1,200 USD payment on that deal; rate 12 % → net $144). The Referral partner's portal login drives the UI (`make_referral_partner_page`); the SA API only creates and reads the commission.
**Test Steps:**
1. Commissions lists it: ACCRUED, its amount, a ⋮ menu.
   → Expected: the row `C#<last 5 of the id>` is listed (paging through the ledger — it is not newest-first); STATUS ACCRUED; AMOUNT = the net amount; a ⋮ menu.
2. ⋮ → Dispute opens 'Raise a Dispute', Submit locked.
   → Expected: the menu offers Dispute; the dialog shows the commission's amount; Submit Dispute disabled with an empty reason.
3. A reason, then Submit Dispute → the commission is DISPUTED.
   → Expected: Submit Dispute enabled once a reason is typed; after submit the API reads `status=disputed` and `disputeReason` = the reason.
4. After a reload the row reads DISPUTED and offers no ⋮ menu.
   → Expected: STATUS DISPUTED; no ⋮ menu.
**Teardown:** none — the DISPUTED commission stays on the shared deal.
**Expected (overall):** the partner can dispute its own commission from the portal, once.
**Note:** PASSED 2026-11-06 (TC 12060317, run_20261106_152005). Steps 1 and 4 soft-collect. The ledger is not newest-first: with 36 rows the new commission sat on page 2 (20/page), so the row is found through "Go to page".

### UI · DASHBOARD

#### PARTNER_UI_DASHBOARD_001
**Test Description:** The partner shell loads for a channel-partner user and lands on the Dashboard. Confirms the shell chrome (brand + nav + profile), partner-only navigation (no SA/tenant-only routes leaked), and Dashboard content loading with no error/authorization banner.
**Setup (precondition):** Log in as the channel-partner user; navigate to the portal root `/` (Dashboard is the default page) and wait for the "Tier & Performance" READY_MARKER.
**Test Steps:**
1. Partner shell chrome renders.
   → Expected: the BlazeUp logo brand in the header (the "PARTNER PORTAL" text was dropped on 2026-10-22), ≥5 sidebar nav links, and the "Open profile menu" control are visible.
2. Only partner navigation is exposed.
   → Expected: partner routes `/dashboard`, `/deals`, `/commissions` present; NO SA/tenant-only routes (`/tenants`, `/billing`, `/plans`, `/partners`, `/connectors`, `/auditLog`).
3. Dashboard content loads with no error/authorization banner.
   → Expected: no "Something went wrong" / "not authorized" / "Unauthorized" / "403" / "Access denied"; the "Tier & Performance" panel is visible in `<main>`.
**Expected (overall):** The partner shell loads for the channel partner with the Dashboard active, partner-scoped nav only, and no error/auth banner.
**Note:** PASSED — verified 2026-07-28 (TC 12060401). Access-control style shell test: proves the partner portal exposes only partner routes and the Dashboard is the default landing page. Negative counterpart: N/A — access-control assertion is embedded (asserts SA-only routes are absent). Idempotency: N/A — read-only view.
#### PARTNER_UI_DASHBOARD_002
**Test Description:** Open the partner Dashboard and confirm the KPI metric cards + main section panels render. Read-only: works with empty data (values may be 0 / USD 0) — verifies the cards render, not specific figures.
**Setup (precondition):** Log in as the channel-partner user; open `/dashboard` via the shell and wait for the "Tier & Performance" READY_MARKER.
**Test Steps:**
1. KPI cards render, each with a metric value.
   → Expected: **Total pipeline ACV**, **Commission paid YTD**, **Active clients** each show a value (e.g. "USD 0" / 0).
2. The main dashboard sections render.
   → Expected: **Tier & Performance**, **Territory Assignments**, **Action Required**, **Pipeline Snapshot** panels are visible.
**Expected (overall):** The dashboard renders its KPI metric cards + all main sections (independent of the data).
**Note:** UPDATED 2026-10-26 — the third card follows the LIVE label "Active clients" (renamed from "Active Tenants" on the build seen 2026-10-26; same rule as the commission card). UPDATED 2026-10-22 — the commission card now follows the LIVE label "Commission paid YTD" (team decision; Figma says "Commission YTD"). Earlier: FAILED — 2026-10-14 (TC 12060402): step 1 stops at **Commission YTD** — the live build labels the card "Commission paid YTD". The dashboard is being rebuilt to the agreed Figma design (node 10604-18631) and this TC asserts the DESIGN labels, so it fails for as long as the build differs; Total pipeline ACV and Active Tenants already match. Previously PASSED — verified 2026-07-28. First DASHBOARD content test — establishes the `DashboardPage` page-object (KPI cards, sections). Empty partner data shows "No Data Found" in Action Required / Pipeline Snapshot. Negative counterpart: N/A — read-only view. Idempotency: N/A.
#### PARTNER_UI_DASHBOARD_003
**Test Description:** The dashboard Tier Progress component shows progress to the next tier. Read-only.
**Setup (precondition):** Log in as the channel-partner user; open `/dashboard` and wait for the "Tier & Performance" READY_MARKER.
**Test Steps:**
1. Tier Progress shows the current tier + "working towards" the next tier + current ARR.
   → Expected: "Tier Progress" present; the **current tier** (REGISTERED/SELECT/ADVANCED/PREMIER), the next-tier copy (**"\<amount\> more to \<next tier\>"**; older builds: "Working towards \<next tier\>"), and **T12M ARR** are shown.
2. Progress metrics are shown.
   → Expected: the **deal count** and **Win rate** are shown in the tier progress panel.
**Expected (overall):** Progress toward the next tier is visible (current tier + next-tier copy + ARR + metrics).
**Note:** PASSED 2026-10-22 (run_20261022_151618): current tier REGISTERED, "$49,998.80 USD more to SELECT", T12M ARR, 141 Deals, Win rate — the Tier & Performance panel is back; **BUG-UI-014 closed**. Earlier: PASSED — verified 2026-07-28 (TC 12060403; current=SELECT, working towards ADVANCED, ARR USD 0). **Plan-vs-live:** the plan also lists a **threshold target**, a **progress bar**, and a **remaining delta** — this build does NOT render those (no `role=progressbar` element, no threshold/remaining text); it shows current tier + next-tier copy + ARR + deals/win-rate. The test asserts what the UI actually renders. Negative counterpart: N/A — read-only view. Idempotency: N/A.
#### PARTNER_UI_DASHBOARD_004 — BLOCKED
**Intent:** Render — the Action Required list HAS pending tasks, so the partner sees next actions (each item shows client/deal name, urgency/status, and an action control).
**Block reason:** No fixture / seeding path to make the Action Required list non-empty. The test partner (channel-partner) has empty data — the section renders its graceful empty state ("Action Required · No Data Found · Looks like there's nothing here yet"). Action-Required items are DERIVED (renewals due, deals needing partner action); there is no partner-side API to seed them, and the existing QA-AUTO deals (pending SA approval) do not surface here. The "has pending tasks" positive path cannot be verified until a partner account with real action items (or a seed hook) is available. Revisit with a data-seeded partner.
**Re-verified 2026-10-23:** still "You're all caught up" on the shared partner (pending deals, won tenants and approved deals present) — which events create a task is not specified; blocked until it is.
#### PARTNER_UI_DASHBOARD_005 — FAILED (by design · BE gap)
**Test Description:** Tier-qualification math on the dashboard — per PRD §2.1/§4.3 the Tier Progress component must surface the next-tier **T12M ARR threshold target**, the **remaining delta** to reach it, and a **progress bar**, in addition to the current tier + ARR.
**Setup (precondition):** Log in as the channel-partner user; open `/dashboard` and wait for the "Tier & Performance" READY_MARKER; locate the Tier Progress component.
**Test Steps:**
1. Current tier + current T12M ARR are shown (baseline).
   → Expected: current tier (REGISTERED/SELECT/ADVANCED/PREMIER) + "T12M ARR" are shown.
2. Next-tier T12M ARR threshold target + remaining delta are shown.
   → Expected: a threshold/target/remaining figure toward the next tier is shown (e.g. "$49,998.80 USD more to SELECT").
3. A progress bar toward the next-tier threshold is shown.
   → Expected: a `role=progressbar` / `<progress>` element is present.
**Expected (overall):** The tier-qualification threshold + remaining delta + progress bar are visible.
**Note:** PASSED 2026-10-22 (run_20261022_151618): the panel shows the remaining delta ("$49,998.80 USD more to SELECT") and a `role=progressbar` labelled "Tier Progress" — **BUG-UI-007 closed**, `be_gap` marker removed. The threshold amount itself is not printed; step 2 accepts threshold OR delta. Earlier: FAILED by design (`be_gap`, excluded from merge gate; **BUG-UI-007**) — verified 2026-07-28 (TC 12060405). The live build renders only the current tier, "Working towards \<next tier\>" copy, current ARR (USD 0), and deal/win-rate counts ("0/0 deals") — it does NOT render any ARR threshold amount, any remaining-delta amount, or a progress bar (no `role=progressbar`). Assertion fails with "confirm with BE". Complements DASHBOARD_003 (which asserts only what the UI *does* render); this TC pins the missing tier-qualification math as a tracked gap. Excluded from the merge gate (`be_gap`). Negative counterpart: N/A — read-only calc view. Idempotency: N/A.
#### PARTNER_UI_DASHBOARD_006 — BLOCKED (needs downgrade-state fixture)
**Intent:** Warn of a pending **tier downgrade** — the dashboard shows a 30-day notice + the grace-quarter info (PRD §2.1/§5.5).
**Block reason:** The test partner is not in a **tier-downgrade-pending** state, and there is no way to seed one (tier downgrade is derived from T12M ARR falling below the current tier's threshold over a grace quarter). With no partner in that state, the 30-day-notice / grace-quarter warning cannot be triggered or verified. Also depends on the tier-qualification math that _005 showed is not fully rendered. Unblock with a partner fixture in the downgrade-pending state (+ the warning UI).
#### PARTNER_UI_DASHBOARD_007 — FAILED
**Test Description:** (Negative guard) The dashboard hides vanity metrics — per PRD §4.3 the first dashboard view shows ONLY actionable/decision-supporting values (pipeline ACV, commission, active tenants, tier progress, action items, pipeline snapshot) and must NOT surface non-actionable "vanity" metrics (page/profile views, impressions, followers, bounce rate, login counts, …).
**Setup (precondition):** Log in as the channel-partner user; open `/dashboard` and wait for the "Pipeline Snapshot" READY_MARKER.
**Test Steps:**
1. Only actionable/decision-supporting KPI metrics are shown.
   → Expected: Total pipeline ACV, Commission paid YTD, Active clients visible.
2. No non-actionable vanity metrics are present.
   → Expected: none of {page views, profile views, impressions, followers, bounce rate, time on page, click-through, logins, vanity} appear in `<main>`.
3. The page hierarchy still highlights the actionable sections.
   → Expected: Action Required, Tier Progress, Pipeline Snapshot are visible.
**Expected (overall):** The dashboard surfaces only actionable metrics + the action/tier/pipeline hierarchy; vanity metrics are hidden.
**Note:** UPDATED 2026-10-22 — step 1 uses the live label "Commission paid YTD" (team decision); step 3 passes again since Tier Progress came back (BUG-UI-014 closed 2026-10-22). Earlier: FAILED — 2026-10-14 (TC 12060407): step 1 stops at **Commission YTD** (the build shows "Commission paid YTD"), and step 3 would also fail on **Tier Progress**, which the build no longer renders (BUG-UI-014). Both are gaps against the agreed Figma design. Previously PASSED — TC 12060407, verified 2026-07-30 (ran green once staging recovered; the earlier "pending verify" was a transient staging MFE outage on 2026-07-28, not a test defect). Negative TC by design (guards absence of vanity metrics). Negative counterpart: this IS the negative guard. Idempotency: N/A — read-only view.
#### PARTNER_UI_DASHBOARD_008 — BLOCKED (Blazey AI feature)
**Intent:** Ask the Blazey AI assistant (dashboard widget) a **deal-status** question → the answer includes the current deal stage, next action, and the BlazeUp rep contact, scoped to the logged-in partner's deals only.
**Block reason:** Depends on the **Blazey AI assistant** (deferred AI feature) — the widget is not available/testable on the current build — plus real deal data for the partner. Unblock when Blazey ships + the partner has deals.
#### PARTNER_UI_DASHBOARD_009 — BLOCKED (Blazey AI feature)
**Intent:** Ask Blazey a **tier-projection** question ("how much more ARR to reach Premier?") → the answer includes current tier, T12M ARR, ARR gap to next tier, and an estimated timeline; figures match the tier progress bar.
**Block reason:** Same as _008 — depends on the Blazey AI assistant (deferred) + tier data. Note the tier-qualification figures it would quote (threshold/gap) are also the ones _005 showed the UI doesn't fully render yet. Unblock when Blazey ships.
#### PARTNER_UI_DASHBOARD_010
**Test Description:** The dashboard's Pipeline Snapshot counts equal the Deals stage tabs, and each column's "Show all (N)" opens Deals on that stage (`/deals?status=registered|approved|won`) listing exactly N deals of that status.
**Setup (precondition):** The channel partner; the Deals stage tabs are read first as the reference, then /dashboard.
**Test Steps:**
1. Each snapshot column count equals its Deals tab.
   → Expected: PENDING / APPROVED / IN PROGRESS / WON = Pending / Approved / In Progress / Won (N).
2. Each 'Show all (N)' opens Deals on that stage with N deals.
   → Expected: per button — `?status=<api status>`, that tab selected, N listed, every row of that status.
**Expected (overall):** the snapshot and its links agree with Deals.
**Note:** PASSED 2026-11-01 (TC 12060410) — Pending 140, Approved 6, In Progress 0 (no button), Won 20. A link is a fresh load of /deals: the TC waits until the list shows that stage.
#### PARTNER_UI_DASHBOARD_011
**Test Description:** The "Closed: Rejected n Lost n Expired n" line under the snapshot equals the Deals tabs, and each counter opens Deals on that stage (`/deals?status=rejected|lost|expired`) with its deals.
**Setup (precondition):** The channel partner; the Deals stage tabs are read first, then /dashboard.
**Test Steps:**
1. Rejected / Lost / Expired equal their Deals tabs.
   → Expected: each counter = its tab (N).
2. Each counter opens Deals on that stage with its deals.
   → Expected: `?status=`, that tab selected, N listed, every row of that status (Expired 0 → an empty list).
**Expected (overall):** the closed counters agree with Deals and link to the right list.
**Note:** PASSED 2026-11-27 (run_20261127_173109) after an automation fix: an empty stage (Expired 0) satisfied the list wait before the stage tabs rendered, so "selected tab" read '' on 2026-11-26; the check now polls until the tab is selected (`wait_selected_stage`). Earlier: PASSED 2026-11-01 (TC 12060411) — Rejected 5, Lost 6, Expired 0.
#### PARTNER_UI_DASHBOARD_012
**Test Description:** The dashboard's Territory Assignments card shows what `GET …/partner/portal/territories` returns, and "View detail" opens Resources, which lists the same territories.
**Setup (precondition):** The channel partner opens /dashboard; the territories response is captured.
**Test Steps:**
1. The Territory card shows what …/territories returned.
   → Expected: "No territories assigned" when the API returns none, else every territory listed.
2. 'View detail' opens Resources, which says the same.
   → Expected: /resources; the same number of territories there.
**Expected (overall):** the card and Resources agree with the API.
**Note:** PASSED 2026-11-01 (TC 12060412) — no territories ("You're open to operate globally…").
#### PARTNER_UI_DASHBOARD_013
**Test Description:** "Register a deal" on the dashboard (Pipeline Snapshot header) opens the deal-registration wizard.
**Setup (precondition):** The channel partner on /dashboard.
**Test Steps:**
1. 'Register a deal' → the wizard opens on step 1.
   → Expected: the Register-a-Deal wizard, "Step 1 of 3".
**Expected (overall):** the dashboard CTA starts a registration in one click.
**Note:** FAILED 2026-11-01 (TC 12060413, **BUG-UI-042**): the button only navigates to /deals — no wizard after 10 s (6 s in the probe); the partner has to click "Register a deal" again there.
### UI · MY_CLIENTS

**Deployed — re-scoped 2026-10-23.** `/clients` ("My Clients") is live on the portal: four counters (Active / Total / Suspended / Churned), a Group By + Filter + search toolbar, an 8-column table (CLIENT, DOMAIN, ARR AT SIGNING, BILLING, SOURCE, CLIENT SINCE, STATUS, ACTIONS) and a client detail at `/clients/<tenant id>` (tabs Overview / Usage / Commission history). It is not a sidebar item on this build — reached by URL. The shared partner's clients come from won deals (the E2E deal-lifecycle TCs add one per run). File: `tests/blazeup/ui/partner/my_clients/test_my_clients.py` · page object `pages/blazeup/partner/clients_page.py`.

#### PARTNER_UI_MY_CLIENTS_002
**Test Description:** My Clients lists the partner's post-close clients; the counters, the table and the pager agree.
**Setup (precondition):** Shared partner (PARTNER_CHANNEL_EMAIL) with at least one client; open `/clients`. No client → BLOCKED.
**Test Steps:**
1. The page shows the four counters and the client table.
   → Expected: Active clients / Total clients / Suspended / Churned each show a number; the columns are CLIENT, DOMAIN, ARR AT SIGNING, BILLING, SOURCE, CLIENT SINCE, STATUS, ACTIONS.
2. Every client row is listed and carries a known status.
   → Expected: rows = "Total clients" = the pager total ("Showing 1 - n of N"); every STATUS is ACTIVE / SUSPENDED / CHURNED; CLIENT SINCE and ARR AT SIGNING are filled on every row.
3. The Active counter equals the ACTIVE rows.
   → Expected: "Active clients" = number of ACTIVE rows.
**Expected (overall):** the list shows every post-close client, consistently with its counters.
**Note:** PASSED 2026-10-23 (5 clients). Read-only. Negative: N/A — a read with no input. Observed, to confirm: the CLIENT and DOMAIN columns print the tenant id (`000388`), not the company name / domain.

#### PARTNER_UI_MY_CLIENTS_003
**Test Description:** The client detail shows ARR, renewal, usage, support tickets and the CSM (PRD §1.3, §4.6).
**Setup (precondition):** Open My Clients and the first client's detail (`/clients/<tenant id>`).
**Test Steps:**
1. The detail page opens on the client with its tabs.
   → Expected: the tenant id is on the page; tabs Overview, Usage, Commission history.
2. ARR is shown.
   → Expected: the "ARR at signing" tile shows an amount.
3. Health score and Support tickets load.
   → Expected: neither section shows "Couldn't load this section".
4. The renewal date and the CSM are shown.
   → Expected: a renewal date and a CSM / Customer Success contact are on the Overview.
5. The Usage tab shows the client's usage.
   → Expected: usage data, not the "Usage isn't available yet" placeholder.
**Expected (overall):** the client card carries everything PRD §4.6 lists.
**Note:** 2026-11-26 (client 000455): step 3 also fails — Health score and Support tickets read "Couldn't load this section" (**BUG-UI-059**, ALSO FAILS); step 4 as before (BUG-UI-023 / 024). Earlier: FAILED 2026-10-23 (client `000388`): steps 1–3 pass; step 4 — no renewal date (**BUG-UI-023**) and no CSM (**BUG-UI-024**) on the page; step 5 — "Usage isn't available yet" (**BUG-UI-025**). Soft-collect, every gap reported in one run. To confirm with the team: bug or not built yet. Seen on an older client (`000204`, probe 2026-10-23): Health score and Support tickets both read "Couldn't load this section"; on `000388` they load.

#### PARTNER_UI_MY_CLIENTS_008
**Test Description:** Filter → Quick Filter → Status (Active / Suspended / Churned) keeps only clients of that status, as many as its counter card shows.
**Setup (precondition):** Open My Clients; read the counter cards Active clients / Suspended / Churned.
**Test Steps:**
1. Quick Filter → Status: Active.
   → Expected: every remaining row's STATUS is ACTIVE; clients listed ("Showing … of N") = the Active clients card.
2. Reopen the page, Quick Filter → Status: Suspended.
   → Expected: every remaining row is SUSPENDED; clients listed = the Suspended card (no row when it is 0).
3. Reopen the page, Quick Filter → Status: Churned.
   → Expected: every remaining row is CHURNED; clients listed = the Churned card (no row when it is 0).
**Expected (overall):** the status quick filter narrows the list to exactly the clients of that status.
**Note:** PASSED 2026-10-26 (TC 12060808; shared partner: 10 Active / 0 Suspended / 0 Churned). Each status starts from a reopened page so filters never stack. The options are `role=tab` chips inside the Filter popover — matching them by page-wide text clicked a STATUS badge / counter card instead. Re-scoped 2026-10-26 from "Health: At risk": the Quick Filter no longer offers Health and the table has no health column, so that check (BUG-UI-026) was closed as obsolete.

#### PARTNER_UI_MY_CLIENTS_009
**Test Description:** Searching a client by name keeps only matching clients; a name matching nothing leaves none.
**Setup (precondition):** Open My Clients; the name searched is the one the CLIENT column prints (what a user would type).
**Test Steps:**
1. Search that client's name.
   → Expected: only that client is listed.
2. Search a name matching nothing.
   → Expected: no client row.
**Expected (overall):** search finds a client by the name the list shows.
**Note:** FAILED 2026-10-23 on step 1: searching `000204` lists nothing — "No matching clients · Client names aren't available yet, so search may not find them." The page itself states the gap (clients have no name; the list prints the tenant id) — **BUG-UI-027**. Step 2 (negative) passes.

- PARTNER_UI_MY_CLIENTS_001 — BLOCKED (Action Required renewal CTA: the dashboard's Action Required lists no renewal task — "You're all caught up"; verified 2026-10-23)
- PARTNER_UI_MY_CLIENTS_004 — BLOCKED (register renewal from client detail: the detail page has no renewal / register control; verified 2026-10-23)
- PARTNER_UI_MY_CLIENTS_005 — BLOCKED (add MSP managed client: My Clients has no add-client control; verified 2026-10-23)
- PARTNER_UI_MY_CLIENTS_006 — BLOCKED (Security: MSP ticket consent default OFF: no MSP consent setting on the page; verified 2026-10-23)
- PARTNER_UI_MY_CLIENTS_007 — BLOCKED (filter "Renewal This Quarter": the Filter quick options are Status + Health only, More options = Billing / Source; verified 2026-10-23)
- PARTNER_UI_MY_CLIENTS_010 — BLOCKED (Blazey client insight: not on the client detail; Blazey AI deferred)
- PARTNER_UI_MY_CLIENTS_011 — BLOCKED (register expansion deal from My Clients: no expansion CTA on the list or the detail; verified 2026-10-23)
- PARTNER_UI_MY_CLIENTS_012 — BLOCKED (expansion reuses the tenant: depends on _011)
- PARTNER_UI_MY_CLIENTS_013 — BLOCKED (ARR after expansion close: depends on _011)
- Observed 2026-10-23, not a TC: the row ⋮ "Client actions" button opens no menu.
#### PARTNER_UI_MY_CLIENTS_014
**Test Description:** Group By Source and the Filter's "More Options" (Source, Billing) narrow My Clients correctly, checked against the `GET …/partner/portal/clients` the page loads. Group By keeps equal values next to each other (no group headers) and is kept in the URL (`?group=`); More Options are multi-selects written to the URL (`?source=partner_referral`…) with the button reading "N Filter".
**Setup (precondition):** The channel partner opens /clients; the clients response is captured (BLOCKED when the partner has no client).
**Test Steps:**
1. Group By Source → same clients, each source in one block.
   → Expected: `?group=` set; every client still listed; equal SOURCE values contiguous.
2. A reload keeps the grouping.
   → Expected: SOURCE still in blocks.
3. More Options · Source = Referral → only Referral clients.
   → Expected: rows = API clients with source referral, all "Referral"; button "1 Filter".
4. + Co-sell, + Billing = Direct → the union, still Direct only.
   → Expected: rows = API clients with source Referral or Co-sell AND billing Direct; SOURCE ∈ {Referral, Co-sell}; BILLING = Direct.
5. Clear both filters → every client is back.
   → Expected: all clients listed; button "Filter".
**Expected (overall):** grouping and the extra filters show exactly the clients they describe.
**Note:** PASSED 2026-10-30 (TC 12060814) — 12 clients (Reseller / Referral 3 / Co-sell 1, all Direct). After a pick the Filter popover may stay open — a Filter click on an open popover closes it, so the page object Escapes until none is left.
#### PARTNER_UI_MY_CLIENTS_015
**Test Description:** My Clients column sorting: CLIENT / ARR AT SIGNING / CLIENT SINCE sort ascending then descending (server-side, `?sort=client|arrCents|attachedAt:<dir>`, `aria-sort` on the header), and a third click returns to the default order (newest client first). CLIENT is expected alphabetical regardless of case (as the Team page sorts).
**Setup (precondition):** The channel partner on /clients (BLOCKED when there is no client); the default order is read first.
**Test Steps:**
1. CLIENT: ascending, then descending.
   → Expected: `?sort=client:asc|desc`; aria-sort; names in alphabetical order, case ignored.
2. ARR AT SIGNING: ascending, then descending.
   → Expected: `?sort=arrCents:asc|desc`; amounts in order.
3. CLIENT SINCE: ascending, then descending.
   → Expected: `?sort=attachedAt:asc|desc`; dates in order.
4. A third click resets to the default order.
   → Expected: no `?sort=`; the order read at setup.
**Expected (overall):** every sortable column orders the list the way a person reads it.
**Note:** FAILED 2026-11-01 (TC 12060815) on step 1 only: CLIENT sorts CASE-SENSITIVELY — ascending "Dell3", "Phat Dat Computer …", then "nhacvui"; descending "nhacvui" first (request `GET …/portal/clients?sort=clientTenantName:asc|desc`) — the same defect as BUG-UI-043 on Deals. Steps 2–4 PASS. ARR sorts by the shown amount in its own currency, not by value: ₫4,800,000 (≈ $186) tops the descending list and ₹1,200 sits among the $1,200 rows — recorded, not asserted.
#### PARTNER_UI_MY_CLIENTS_016
**Test Description:** Every tab of a client's detail page opens, is selected and renders its sections without a load error: Overview, Usage, Company profile (added 2026-11-01) and Commission history; Company profile's "Created" equals the list's CLIENT SINCE.
**Setup (precondition):** The channel partner opens the first client's detail from /clients (BLOCKED when there is no client).
**Test Steps:**
1. Overview: selected, its sections render, nothing fails.
   → Expected: Client information, Health score, ARR at signing, Commission terms, Support tickets; no "Couldn't load this section".
2. Usage: selected, its sections render, nothing fails.
   → Expected: AI spend, Daily tokens, Agent usage, Top keywords.
3. Company profile: selected, its sections render, nothing fails.
   → Expected: Company & legal, Billing & subscription, Legal entities; Created = CLIENT SINCE.
4. Commission history: selected, its sections render, nothing fails.
   → Expected: DATE / TYPE / STATUS / NET AMOUNT (or its empty state).
**Expected (overall):** the whole client record is reachable and loads.
**Note:** FAILED 2026-11-26 (run_20261126_124652, client 000455; same on 000454) — **BUG-UI-059**: Overview (Health score, Support tickets), Usage and Company profile read "Couldn't load this section"; the portal clients API returns health / tickets / tenant {available: false, reason: UNAVAILABLE}. PASSED 2026-11-03. Earlier: PASSED 2026-11-01 (TC 12060816), client 000417. Observed, not asserted: Company profile → Billing & subscription shows Plan "—", Status TRIAL and Seats 1 / 0 for a tenant won on "Enterprise Test New (v3)" with 2 seats.

### UI · MY_PIPELINE

#### PARTNER_UI_MY_PIPELINE_001
**Test Description:** Register-a-Deal wizard, step 1: entering valid company details advances the wizard to the next step and preserves the entered data. Modal-only (open → fill → advance → back); does not submit, so no deal is created.
**Setup (precondition):** Log in as the channel-partner user; open `/deals`; click "Register a deal" to open the wizard (opens on "Step 1 of 3 — Register company").
**Test Steps:**
1. Enter company details (name, domain, country) + primary contact (name, email), then verify each field holds the entered value.
   → Expected: every field **echoes** the entered value (company name, domain, contact name, email — no silent mutation/clear), a country is selected, and — with all required fields filled — "Next" becomes **enabled**. ("Valid" here = required-complete + values echoed; this build does not format-check the fields — that gap is _003.)
2. Click Next.
   → Expected: wizard advances to **Step 2 of 3 (Deal info)** and the Deal-info content renders (a step-2-only field, e.g. "Expected close date", is visible — proving it landed on Deal info, not just a counter change). Deep Deal-info field testing is _008–_012.
3. Go Back to step 1.
   → Expected: returns to Step 1 of 3 and the **company name is preserved**.
**Expected (overall):** Valid step-1 details advance the wizard and the data persists across steps.
**Note:** PASSED — verified 2026-07-24 (TC 12060201). **Plan-vs-live:** the plan says "advances to the contact step", but the live wizard puts the primary contact IN step 1 ("Register company"); a valid step 1 advances to step 2 ("Deal info"). Validation is enforced by **disabling "Next"** until required fields are filled (no inline error text on this build). Not affected by the deals-list defect (_024/_025) — the wizard is a standalone modal. Negative counterpart: **_002**. Idempotency: N/A — modal navigation, does not submit/create.

#### PARTNER_UI_MY_PIPELINE_002
**Test Description:** Negative counterpart of _001: leaving the required **company name** blank blocks the wizard from advancing; providing it unblocks — proving company name is required.
**Setup (precondition):** Open `/deals`; launch the Register-a-Deal wizard (Step 1 of 3).
**Test Steps:**
1. Fill every OTHER required field (domain, country, contact name, email) and leave ONLY company name blank.
   → Expected: the company field is confirmed blank while the others hold their values; "Next" stays **disabled** and the wizard stays on Step 1 of 3 — so the block is attributable **only** to the missing company name.
2. Fill the company name.
   → Expected: "Next" becomes **enabled** (company name was the blocking required field).
**Expected (overall):** A blank required field (company name) prevents advancing; filling it allows advancing.
**Note:** PASSED — verified 2026-07-24 (TC 12060202). **Plan-vs-live:** the plan says "required field error is shown", but this build shows NO inline error text — it enforces required fields by **disabling "Next"**, so the test asserts the disabled→enabled transition instead of an error message. Idempotency: N/A (negative validation, no submit).
#### PARTNER_UI_MY_PIPELINE_003
**Test Description:** Negative: a domain that breaks the Domain-field rule (letters, numbers, hyphens only — no dots or symbols, e.g. `my-company`) must be rejected with a format error (block advancing or flag the field). All cases run (collected).
**Setup (precondition):** Open the Register-a-Deal wizard (step 1) with valid company name, country, and primary contact; vary only the Domain field.
**Test Steps:** (each = enter a malformed domain, blur, check it is rejected)
1. `@@@` (symbols) → Expected: rejected (Next disabled or field flagged, inline "Use letters, numbers, and hyphens only — no dots or symbols").
2. `ab cd` (space) → Expected: rejected.
3. `acme.com` (contains a dot) → Expected: rejected.
4. `http://x.com` (scheme + dot + symbols) → Expected: rejected.
**Expected (overall):** A malformed domain is rejected with a clear format error; no deal is created.
**Note:** PASSED — verified 2026-09-30 (TC 12060203). FE now validates the Domain field (BUG-UI-003 fixed). Input set revised 2026-09-30: `notadomain` was removed — it is a VALID subdomain label under the rule (no dots/symbols), so listing it as invalid made the TC fail falsely; replaced with `acme.com` (dot). Positive sibling: _001. Idempotency: N/A (no submit).
#### PARTNER_UI_MY_PIPELINE_004
**Test Description:** In the register wizard, entering a domain (subdomain label) already reserved by another active deal shows an inline active-account/conflict warning; a free domain shows none. UI-only (no submit).
**Setup (precondition):** Prove via the partner `check-domain` API which candidate label is reserved (`available=false`) vs free (`available=true`) — so the UI assertion is not circular. Open the wizard with valid company/country/contact. NOTE: the "Domain" field is a **subdomain label** (lowercase/numbers/hyphens, no dots) — placeholder "acme.com" is misleading; a value with dots returns 400 from check-domain.
**Test Steps:**
1. Enter the RESERVED domain (proven `available=false`, e.g. "test").
   → Expected: inline warning shows, e.g. **"This domain is already taken. Please try a different one."** (wording since the check-domain change of 2026-10-05 for a domain whose tenant already exists; a domain held by another active deal keeps the older "reserved by another active deal … conflict queue") (Next stays enabled — the deal would enter the conflict queue on submit, not blocked.)
2. Enter an AVAILABLE domain (proven `available=true`) — control.
   → Expected: no reserved/active-deal warning.
**Expected (overall):** A reserved domain surfaces the inline active-account/conflict warning; a free domain does not.
**Note:** PASSED — re-verified 2026-10-14 (TC 12060204) after the warning wording changed to "already taken"; it failed 2026-10-13/14 only because the test matched the old wording. Originally verified 2026-07-27. On blur the field calls `GET /v1/partner/portal/check-domain?domain=<label>`; `available=false` (reason e.g. `deal_won`) drives the inline warning. Reserved/free state is proven via that API first (non-circular). If no reserved label exists among the candidates, the test SKIPS with a clear reason (never false-passes). The submit → conflict-queue outcome is _005. Negative/control: the available-domain branch (no warning) is included. Idempotency: N/A (read-only check).
#### PARTNER_UI_MY_PIPELINE_005
**Test Description:** Submit the full register wizard on a domain another partner's active deal already holds (the conflict path). PRD §4.4: the wizard warns on domain blur but the partner can still submit, and the deal enters the conflict queue.
**Setup (precondition):** Seed an active partner and register a deal for it over the SA API on a fresh domain (that deal now holds the domain). Open the wizard as the shared partner; fill step 1 (company, the held domain, country, contact).
   → Expected: the inline warning "reserved by another active deal … conflict queue" shows.
**Test Steps:**
1. The warning does not block: advance to Deal info.
   → Expected: "Next" is enabled on the held domain; the wizard reaches Step 2 of 3.
2. Fill Deal info — plan (billing cycle auto-sets), granted seats, expected close date (next month) → advance to Summary.
   → Expected: with Deal info complete, "Next" is enabled; wizard reaches Step 3 of 3 (Summary).
3. Tick "I confirm this deal is in <currency>" (required since 2026-10; "Submit Deal" stays disabled until it is ticked), then click "Submit Deal".
   → Expected: submission succeeds — `POST /v1/partner/portal/deals` returns **201** and a deal id.
**Teardown:** reject both deals (the holding one and the one the wizard created) over the SA API; the seeded partner is deleted by its fixture.
**Expected (overall):** On a domain another partner's deal holds, the wizard warns, still submits, and the deal is created.
**Note:** **be_gap — BUG-UI-034 (Open, 2026-10-26)**, outside the merge gate: `GET /v1/partner/portal/check-domain` answers `available: true` for a domain another partner's Registered or Approved deal holds, so no warning shows (the Setup check fails). The conflict itself is still detected after submit (SA Deals marks both deals "You resolve this conflict"). Rewritten 2026-10-26: the TC used to take the first "taken" label from a fixed list ("test"); since the 2026-10-05 check-domain change such a label exists as a tenant/DNS record, answers "This domain is already taken" and DISABLES Next (run_20261026_151133) — a different rule, not the conflict path. Whether that block is intended (PRD §4.4 says a tenant domain may still be submitted) is an open PO question. Earlier history: PASSED 2026-10-14 (201); a false PASS on 2026-10-14 was removed by capturing the POST. Negative/conflict detection is also covered by API `2060204`. Idempotency: N/A here (duplicate-register is _022).
#### PARTNER_UI_MY_PIPELINE_006
**Test Description:** Negative (required): leaving the primary-contact **email** blank blocks the wizard from advancing; providing a valid email unblocks — proving the email is required.
**Setup (precondition):** Open the wizard (Step 1); fill every other required field (company name, domain, country, contact name).
**Test Steps:**
1. Leave contact email blank (others filled).
   → Expected: email field confirmed blank while others hold values; "Next" stays **disabled** — block attributable only to the missing email.
2. Fill a valid email.
   → Expected: "Next" becomes **enabled**.
**Expected (overall):** A blank required email prevents advancing; a valid email allows it.
**Note:** PASSED — verified 2026-07-27 (TC 12060206). Same mechanism as _002: required fields enforced by disabling "Next" (no inline error text). Idempotency: N/A (validation, no submit).

#### PARTNER_UI_MY_PIPELINE_007
**Test Description:** Negative (fail-by-design): a malformed contact **email** must be rejected with a format error (block advancing or flag the field). All cases run (collected).
**Setup (precondition):** Open the wizard (Step 1) with valid company/domain/country/contact-name; vary only the email.
**Test Steps:** (each = enter a malformed email, blur, check it is rejected)
1. `notanemail` (no @) → Expected: rejected. **Currently FAILS** — accepted (field keeps value, Next enabled, not flagged).
2. `abc@` (no domain) → Expected: rejected. **Currently FAILS** — accepted.
3. `abc@x` (no TLD) → Expected: rejected. **Currently FAILS** — accepted.
4. `a b@x.com` (space) → Expected: rejected. **Currently FAILS** — accepted.
**Expected (overall):** A malformed email is rejected with a clear format error; no deal is created.
**Note:** PASSED — re-verified 2026-08-10 (TC 12060207); previously FAILED by design (`be_gap`, **BUG-UI-004**, now Closed). The FE added the missing validation, so the `be_gap` marker was removed and this TC is back inside the merge gate. Original gap, kept for history: The register wizard performs **no email-format validation**: every malformed email (even `notanemail` / `a b@x.com` with a space) is accepted — the field keeps the value, "Next" stays enabled, and the field is never flagged (`aria-invalid` unset). Same class of gap as _003 (domain). **Confirm with FE** — add email-format validation on the contact email field. Positive sibling: _001. Idempotency: N/A (no submit).
#### PARTNER_UI_MY_PIPELINE_008
**Test Description:** The deal type follows the partner type (requirement 2.2) and persists to the Summary. The expected deal type is looked up for the logged-in partner in `utils/partner_rules.py` — never hard-coded: Channel (= Reseller/VAR) → **Reseller**, Referral → **Referral**; SI and MSP are not defined by the requirement, so the TC reports BLOCKED for them. UI-only (no submit).
**Setup (precondition):** Read the UI partner's profile (`partner_profile`: code / type / tier) before any UI login; open the wizard; complete step 1 (company/domain/country/contact).
**Test Steps:**
1. On Deal info, the deal type shows the value the partner type maps to, and no other deal type is offered.
   → Expected: e.g. a Channel partner sees the read-only badge "Reseller"; "Referral" and "Co-sell" are absent.
2. Complete Deal info (plan/seats/date) → continue to Summary.
   → Expected: reaches Step 3 of 3 (Summary).
3. Summary persists that deal type.
   → Expected: Summary shows **Deal type = <the same value>**.
**Expected (overall):** The wizard gives the partner the deal type its partner type defines, and it persists across navigation to the Summary.
**Note:** PASSED — re-verified 2026-10-14 (TC 12060208) on PAR-016854 (Channel, Registered): badge **RESELLER**, Summary "Reseller", register POST `dealType=reseller`. History: until 2026-10-09 the wizard showed a fixed "Referral" for every partner and this TC hard-coded "Referral"; it failed 2026-10-13/14 when the Channel partner correctly got "Reseller" — the hard-coded word broke, not the product. The mapping now lives in one place (`utils/partner_rules.py`) for every TC that needs it. Open question for the PO (not a test failure): the PRD rate table gives the Registered tier no Reseller margin ("—"), yet the wizard shows "Margin · 10%".
#### PARTNER_UI_MY_PIPELINE_009
**Test Description:** A reseller deal offers the reseller billing path. The partner type fixes the deal type (requirement 2.2), so "choose reseller" means: a Channel (Reseller/VAR) partner's wizard is on Reseller, and the deal is priced on the reseller MARGIN model, not a referral fee. Read up to the Summary — no submit, no deal created.
**Setup (precondition):** The UI partner's type (`partner_profile`) maps to deal type Reseller (`utils.partner_rules`), else BLOCKED. Open the wizard, complete step 1.
**Test Steps:**
1. Deal info is a Reseller deal; picking a plan prices it.
   → Expected: deal type RESELLER; after plan + 10 seats the billing cycle is set and Estimated ACV shows an amount.
2. The Summary prices the deal on the reseller margin model.
   → Expected: "Deal type Reseller", "Margin on Year-1 ACV", "Model Margin".
3. Estimated commission = margin rate × Estimated ACV.
   → Expected: a "Rate n%" is shown and ESTIMATED COMMISSION = rate × Estimated ACV.
**Expected (overall):** a reseller partner's deal is on the reseller billing path with a consistent margin.
**Note:** PASSED 2026-10-23 (TC 12060209: RESELLER, ₹24,000 ACV, Rate 10% · Registered tier, commission ₹2,400). Re-scoped from BLOCKED (2026-07-27: the wizard then showed a fixed "Referral" badge). Negative: N/A — the deal type is not selectable. The deal currency is the plan's (INR on staging).

#### PARTNER_UI_MY_PIPELINE_023
**Test Description:** A reseller deal has NO end-client price field (PRD §1.2 / Scenario B: the reseller sets its own end-client price outside BlazeUp — the platform never asks for or stores it). No submit, no deal created.
**Setup (precondition):** As _009 — a Reseller-type UI partner, wizard open past step 1.
**Test Steps:**
1. Deal info of the reseller deal asks no end-client price.
   → Expected: no field / label matching "end-client price", "customer price" or "resale price".
2. The Summary shows no end-client price.
   → Expected: "Deal type Reseller" and no end-client price.
**Expected (overall):** the reseller wizard never collects an end-client price.
**Note:** PASSED 2026-10-23 (TC 12060223). Re-scoped from BLOCKED (reseller was not offered in the wizard until 2026-10-13). API twin: PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_006 / _016.

#### PARTNER_UI_MY_PIPELINE_010
**Note (BLOCKED):** Choose co-sell deal type → co-sell option captured. Blocked (verified live 2026-07-27): same as _009 — the wizard's deal type is a fixed read-only "Referral" badge with no selector; "Co-sell" is not offered in the UI. No control to choose co-sell. (API supports `co_sell`.) Unblock when the wizard exposes a deal-type selector with co-sell.
#### PARTNER_UI_MY_PIPELINE_011
**Test Description:** The review Summary (step 3) displays all entered data. Fills the wizard with known unique values (company / domain / contact name / email) + deal info, reaches the Summary, and confirms every entered value is shown for review. Verified at the Summary (pre-submit); no submit → no deal created.
**Setup (precondition):** Open the wizard; fill step 1 (company/domain/country/contact) + Deal info (plan/seats/expected close date) with known data.
**Test Steps:**
1. Summary shows the entered COMPANY + CONTACT values.
   → Expected: the unique company name, domain, contact name, and email are all visible on the Summary.
2. Summary shows the DEAL section fields.
   → Expected: Deal type = the value the partner type maps to (`utils/partner_rules.py`; **Reseller** for the Channel test partner), plus Expected close date, Plan source, and Country rows are shown.
**Expected (overall):** The Summary reflects every entered value for review before submission.
**Note:** PASSED — re-verified 2026-10-14 (TC 12060211). It failed 2026-10-13/14 only because step 2 hard-coded "Referral"; the deal type now comes from the partner rules (see _008). Originally verified 2026-07-27. Uses 4 unique text inputs (company/domain/contact/email) asserted verbatim on the Summary → strong proof the entered data is displayed. Verified pre-submit (no submit → no side-effect). Idempotency: N/A.
#### PARTNER_UI_MY_PIPELINE_012
**Test Description:** Performance — a valid deal registration returns a success response within 2 seconds. Submits the full wizard with a valid (available) domain and measures the register API's own network round-trip.
**Setup (precondition):** Open the wizard; fill step 1 (company/domain/country/contact) + Deal info (plan/seats/expected close date) with a unique available domain.
**Test Steps:**
1. Submit the deal.
   → Expected: `POST /v1/partner/portal/deals` returns **2xx** (201) with a deal id.
2. Measure the response time.
   → Expected: the request→response round-trip is **< 2000 ms** (measured from the request's network timing: responseEnd − requestStart; excludes UI render).
**Expected (overall):** A valid registration succeeds and the API responds within the 2s budget.
**Note:** PASSED — verified 2026-07-27 (TC 12060212; observed ~642 ms). Measures the register API round-trip (server + network), not full UI render. Side-effect: submitting creates a real deal (no delete API — see _005; deal id logged in the run). A staging blip can push it over 2s → re-run before filing a perf bug. Idempotency: N/A here (duplicate-register is _022).
#### PARTNER_UI_MY_PIPELINE_013
**Test Description:** Performance/mobile — the deal registration flow finishes under 90 seconds on a mobile viewport (375×812). Completes the full wizard and submits at mobile width, timing the whole flow (open wizard → submitted).
**Setup (precondition):** Resize the page to 375×812; open the wizard.
**Test Steps:**
1. At mobile width, fill step 1 (company/domain/country/contact) and advance.
2. Fill Deal info (plan/seats/expected close date) and advance to Summary.
3. Submit → the register succeeds and the whole flow completes within budget.
   → Expected: `POST /v1/partner/portal/deals` 2xx (201); elapsed from opening the wizard to the success response is **< 90 s**.
**Expected (overall):** The registration is completable on mobile within 90 seconds.
**Note:** PASSED — verified 2026-07-27 (TC 12060213; observed ~6 s, well under 90 s). All wizard controls (dropdowns, date picker, submit) work at 375×812. Side-effect: submitting creates a real deal (no delete API — see _005; deal id logged). Partner UI login can flake (login page slow to render) → the run may BLOCK on a login timeout; re-run. Idempotency: N/A.
#### PARTNER_UI_MY_PIPELINE_014
**Test Description:** Open My Pipeline (the Deals page) and confirm all deal stages and their counts are visible — the pipeline shows the 6 stage tabs (All / Pending / Approved / Won / Lost / Expired), each with a numeric deal count, plus the pipeline summary and the Register CTA. Read-only: works with an empty pipeline (counts may be 0) — it verifies the stages RENDER, not any specific data.
**Setup (precondition):** Log in once as the configured channel-partner user; open `/deals` via the shell and wait for the "Deal Pipeline" READY_MARKER.
**Test Steps:**
1. All 6 pipeline stage tabs are visible.
   → Expected: All, Pending, Approved, Won, Lost, Expired tabs all render (role=tab).
2. Every stage tab shows a numeric deal count.
   → Expected: each tab shows an integer count ≥ 0 (e.g. "All 0").
3. Pipeline summary + Register CTA are visible.
   → Expected: the summary KPI cards (Total Estimated ACV (Won) / Pending approval / Won / Conflict detected) and the "Register a deal" button are visible.
**Expected (overall):** The pipeline renders all 6 stages with counts + summary + Register CTA (independent of how many deals exist).
**Note:** UPDATED 2026-10-21 for the Deals redesign: stage controls read "Stage (count)" (role=tab), and the "… deals in your pipeline" line became a strip of 4 KPI cards — step 3 now checks those cards. PASSED again 2026-10-21. Earlier: PASSED — verified 2026-07-24 (TC 12060214). All 6 stages render with counts (0 on the empty test pipeline); summary + Register CTA visible. First MY_PIPELINE content test — establishes the `DealsPage` page-object (stage tabs, counts, controls) reused by the filter/card TCs (_024/_025/_026/_027/_033). Negative counterpart: N/A — a read-only view has no invalid-input surface. Idempotency: N/A — read-only (creates nothing).
#### PARTNER_UI_MY_PIPELINE_015
**Test Description:** Open an Approved deal's detail and confirm the Activity Log tab shows the registration and approval history, each with a readable actor and a date.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 137 live on 2026-10-21, 4 of them Approved); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle. Then switch to the Approved stage and open the first deal's detail drawer.
**Test Steps:**
1. Open the Activity Log tab → the timeline renders.
   → Expected: at least 2 entries (registered + reviewed).
2. The registration entry names the partner and a date.
   → Expected: a "Deal registered" entry whose actor is the partner's name (not an id) and whose meta carries a date.
3. The approval entry names the reviewer (a person, not an id) and a date.
   → Expected: a "Deal reviewed"/approved entry whose actor is the reviewer's name and whose meta carries a date.
**Teardown:** none — read-only.
**Expected (overall):** the deal timeline shows who registered and who approved the deal, and when.
**Note:** PASSED 2026-11-03 (TC 12060215) — the Activity Log now reads "Registered by Trang Le" / "Approved by QA Automation" (BlazeUp badge), each over its date: the reviewer is a name, so BUG-UI-015 no longer reproduces. The parser was updated to the new entry layout ("<Action> by <actor>" over a date line; it had read "actor · date"). Earlier: FAILED 2026-10-21 (TC 12060215) — step 3: the reviewer is rendered as a raw user id (`6aa38ceace02b83220d35283`) instead of a name — **BUG-UI-015** (Open, logged 2026-10-21). The drawer was redesigned on 2026-10-21 into tabs Deal / Plan / Earnings / Activity Log; the timeline lives on Activity Log. Steps 2-3 are soft-collected.
- PARTNER_UI_MY_PIPELINE_016 — BLOCKED (accept co-sell override proposal: co-sell deal type not offered in the wizard + needs a proposal; feature absent)
- PARTNER_UI_MY_PIPELINE_017 — BLOCKED (Negative: co-sell override ≤ $100K unavailable: co-sell not offered in the UI)
- PARTNER_UI_MY_PIPELINE_018 — BLOCKED (co-sell override > $100K requires written agreement: co-sell not offered in the UI)
- PARTNER_UI_MY_PIPELINE_019 — BLOCKED (enrich on blur valid domain: no enrichment feature — verified live 2026-07-30, Headcount is a manual "Select range" dropdown + Logo is a manual URL field; blur only derives the tenant subdomain)
- PARTNER_UI_MY_PIPELINE_020 — BLOCKED (choose modules of interest: no modules-of-interest selection in the wizard — verified live 2026-07-30, step 2 has deal type/plan/seats/region/close date only)
- PARTNER_UI_MY_PIPELINE_021 — BLOCKED (register conflict-lost prospect after 90 days: needs a conflict-lost deal aged 90 days — time-based data not available)
- PARTNER_UI_MY_PIPELINE_022 — BLOCKED (Negative: no registration → commission not awarded — behavioural/backend outcome, no partner-UI action). v1 mechanism (LLD `commission-recurring-accrual` §6.1): no registration → no WON deal with `wonTenantId` → a `payment.succeeded` for that tenant hits `accrual_no_won_deal` and skips → no `ACCRUED` row. This is an API/log-observable assertion (no ACCRUED row after a payment for an unattributed tenant), not a partner-UI one → better placed as an API accrual-negative TC than a UI TC.
#### PARTNER_UI_MY_PIPELINE_024
**Test Description:** Click a deal row in My Pipeline and confirm the Deal Detail drawer opens in place (no route change).
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle.
**Test Steps:**
1. Click the first deal row → the Deal Detail drawer opens.
   → Expected: a dialog with the heading "Deal Detail" becomes visible.
2. The drawer opens in place (URL stays on /deals).
   → Expected: the page URL is unchanged — detail is a drawer, not a new route.
**Teardown:** none — read-only.
**Expected (overall):** a deal row opens its detail drawer on the pipeline page.
**Note:** PASSED — verified 2026-10-14 (TC 12060224). Unblocked after the BE fixed `GET /v1/partner/portal/deals` (was 400 "Invalid id: 'pro-v1'" on legacy-slug plan refs) — re-probed live 2026-10-02: 200, 20 rows/page, total 102. Negative/Idempotency: N/A — read-only view.
#### PARTNER_UI_MY_PIPELINE_025
**Test Description:** Open the Filter control on My Pipeline and confirm the filter builder popover opens.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle.
**Test Steps:**
1. Click Filter → the filter popover opens.
   → Expected: the radix filter popover is visible.
2. The popover exposes the filter builder ('Add Filter' control).
   → Expected: an "Add Filter" control is present inside the popover.
3. '+ Add Filter' follows the free fields — adds a row, or is disabled when none.
   → Expected: read the field combobox options and the rows in use; with a free field, a click adds exactly one row (field + value); with none, '+ Add Filter' is disabled.
**Teardown:** none — read-only.
**Expected (overall):** the advanced-filter entry point opens and is interactive.
**Note:** PASSED 2026-11-03 (TC 12060225) after step 3 was re-scoped: the builder's only field is now Deal Type and the opening row already uses it, so '+ Add Filter' is **disabled** (probed live 2026-11-03) — BUG-UI-017 (an enabled button that did nothing) no longer reproduces. The add-a-row branch runs again once a second field exists. Earlier: PASSED — verified 2026-10-14 (TC 12060225). Unblocked after the BE fixed `GET /v1/partner/portal/deals` (was 400 "Invalid id: 'pro-v1'" on legacy-slug plan refs) — re-probed live 2026-10-02: 200, 20 rows/page, total 102. **Step 3 added 2026-10-21** for **BUG-UI-017** (FE: '+ Add Filter' does nothing — reproduced by automation 2026-10-21, run_20261021_172600: rows stay 1 after the click). FAILED since 2026-10-21. **Re-scoped:** the original intent was "filter by company text", but the portal has **no free-text search box** — filtering is a radix "builder" (field combobox, default Deal Type, + Add Filter). This TC covers the entry point; applying a filter and asserting narrowed results needs a dedicated builder-interaction spec (follow-up). Real list narrowing is covered by _035 (stage control). Negative/Idempotency: N/A — read-only.
#### PARTNER_UI_MY_PIPELINE_026
**Test Description:** Filter the pipeline by Deal Type = Referral and confirm the list narrows to Referral deals only.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 137 live on 2026-10-21, 4 of them Approved); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle. Precondition checked at run time: at least one non-Referral deal exists — EVERY page is scanned (the list is sorted by last update; on 2026-10-27 the first non-Referral deal was on page 7), otherwise BLOCKED.
**Test Steps:**
1. Apply Deal Type = Referral → one filter is active.
   → Expected: the Filter control reads "1 Filter"; the list re-fetches (the total is read once it changes, up to 10 s).
2. Every listed deal is a Referral deal.
   → Expected: every row's DEAL TYPE is REFERRAL, on every page of the filtered list.
3. The total drops below the unfiltered total.
   → Expected: the footer "Showing a - b of N" total is smaller than before filtering.
**Teardown:** none — a filter is client state.
**Expected (overall):** the Deal Type filter narrows the pipeline. Also covers the "apply a filter" half of _025.
**Note:** PASSED 2026-10-27 twice (TC 12060226): 166 deals → 130 after the filter, all Referral across every page; **BUG-UI-016 no longer reproduces** (close pending QA review). Two test fixes the same day: the precondition scanned page 1 only (BLOCKED although Reseller deals existed on page 7) and step 3 read the total before the filtered list had re-fetched (still 166 → a false FAIL). History: FAILED 2026-10-21 (TC 12060226) — steps 2-3: the list is unchanged (Reseller rows remain, total stays 137). The FE does send `dealType=referral`; the BE ignores it: `GET /v1/partner/portal/deals?dealType=referral|reseller|bogus` all answer 200 with total 137 (a `status` filter does narrow). **BUG-UI-016** (BE, Open, 2026-10-21). Steps 2-3 are soft-collected.
- PARTNER_UI_MY_PIPELINE_027 — BLOCKED (filter by module: same deals-list 400 + no "module" concept in the deal model/wizard)
#### PARTNER_UI_MY_PIPELINE_028
**Test Description:** Confirm a shared note can be added from an Approved deal's detail drawer.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 137 live on 2026-10-21, 4 of them Approved); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle. Then switch to the Approved stage and open the first deal's detail drawer.
**Test Steps:**
1. The drawer offers an 'add note' control.
   → Expected: an add-note control (button or text area) exists on one of the four drawer tabs.
**Teardown:** none — nothing is posted.
**Expected (overall):** a partner can add a shared note to a deal.
**Note:** FAILED 2026-10-21 (TC 12060228) — no add-note control on any tab; the drawer only shows the registration NOTES read-only. **BUG-UI-018** (Minor/P3, deferred to a later phase — FE has no resource now). Posting a note and asserting author + timestamp will be added as step 2 once the control exists.
#### PARTNER_UI_MY_PIPELINE_029
**Test Description:** Confirm a document can be uploaded from an Approved deal's detail drawer.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 137 live on 2026-10-21, 4 of them Approved); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle. Then switch to the Approved stage and open the first deal's detail drawer.
**Test Steps:**
1. The drawer offers an upload-document control.
   → Expected: an upload/attach control or a file input exists on one of the four drawer tabs.
**Teardown:** none — nothing is uploaded.
**Expected (overall):** a partner can attach a document to a deal.
**Note:** FAILED 2026-10-21 (TC 12060229) — no upload control on any tab. **BUG-UI-019** (Minor/P3, deferred to a later phase). Uploading and asserting the document appears will be added as step 2 once the control exists.
#### PARTNER_UI_MY_PIPELINE_030
**Test Description:** Confirm an Approved deal's detail shows the BlazeUp rep assigned on SA approval.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 137 live on 2026-10-21, 4 of them Approved); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle. Then switch to the Approved stage and open the first deal's detail drawer.
**Test Steps:**
1. The drawer shows the assigned BlazeUp rep.
   → Expected: a rep section (name, photo, email, scheduling link) on one of the four drawer tabs.
**Teardown:** none — read-only.
**Expected (overall):** the partner can see who their BlazeUp rep is for an approved deal.
**Note:** **RETIRED 2026-11-27 (TC 12060230 removed from code and registry).** The portal has no flow for a BlazeUp employee to work a deal with the partner, so whether a rep is assigned does not matter to the partner (QA decision 2026-11-27, following PRD_CHANGES D6). Kept here for history. 2026-11-27: BUG-UI-020 CLOSED — NOT A BUG: assigning a BlazeUp rep to a deal was stopped by the PO (PRD_CHANGES_vi.md D6, 2026-11-05); still no rep section on run_20261127_105736, which is now expected. This TC needs re-scoping or retiring. Earlier: FAILED 2026-10-21 (TC 12060230) — no rep section on any tab, and the deal returned by `GET /v1/partner/portal/deals` carries no rep field either. **BUG-UI-020** (Minor/P3, deferred to a later phase; BE + FE).
#### PARTNER_UI_MY_PIPELINE_031
**Test Description:** On an Approved deal with a running protection clock, "Request extension" must open a protection-extension request.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 137 live on 2026-10-21, 4 of them Approved); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle. Then switch to the Approved stage; the first deal's PROTECTION cell shows days left.
**Test Steps:**
1. Deal actions → 'Request extension'.
   → Expected: the row's "Deal actions" (⋮) menu offers "Request extension" and it can be chosen.
2. An extension request form opens (reason + submit).
   → Expected: a dialog for the extension request with a reason field — not the plain Deal Detail drawer.
**Teardown:** none — nothing is submitted.
**Expected (overall):** a partner can start a protection-extension request from the pipeline.
**Note:** FAILED 2026-10-21 (TC 12060231) — "Request extension" opens the same Deal Detail drawer as "View details"; no form, and only `GET /portal/deals/{id}` is sent. **BUG-UI-021** (FE, Open — FE confirmed the item is a placeholder). Submitting the request will be added once the form exists.
- _(unnumbered)_ Reseller marks deal Won — BLOCKED (reseller marks deal Won / self-confirm: reseller deal type not offered in the UI)
- _(unnumbered)_ Reseller billing tag on pipeline card — BLOCKED (pipeline card shows reseller billing tag: deals-list 400 → no card renders + reseller not offered)
#### PARTNER_UI_MY_PIPELINE_032
**Test Description:** On a partner with deals, the My Pipeline deals table renders rows and the expected columns.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle.
**Test Steps:**
1. The deals table shows the expected column headers.
   → Expected: headers include DEAL ID, DOMAIN, DEAL TYPE, ESTIMATED ANNUAL, STATUS.
2. At least one deal row is rendered.
   → Expected: ≥ 1 data row (not the "No deals found" empty state).
3. The first row carries a Deal ID and a STATUS value.
   → Expected: both cells are non-empty.
**Teardown:** none — read-only.
**Expected (overall):** the deals list renders (the regression that blocked _024/_025).
**Note:** PASSED — verified 2026-10-14 (TC 12060234). Negative/Idempotency: N/A — read-only.

#### PARTNER_UI_MY_PIPELINE_033
**Test Description:** A pipeline stage control filters the list to that status.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle.
**Test Steps:**
1. Pick a non-empty stage that fits on one page (1..20 deals).
   → Expected: a non-'All' stage button whose count is 1..20 exists.
2. Click the stage and the list shows exactly its deals.
   → Expected: rendered row count equals the stage's count (polled — the table re-renders client-side).
3. Every rendered row has that stage's STATUS.
   → Expected: each row's STATUS matches the stage.
**Teardown:** none — read-only.
**Expected (overall):** stage controls narrow the list correctly.
**Note:** PASSED — verified 2026-10-14 (TC 12060235). Stage controls are BUTTONS "<Stage> <count>" (All/Pending/Approved/In Progress/Won/Lost/Expired). Negative/Idempotency: N/A — read-only.

#### PARTNER_UI_MY_PIPELINE_034
**Test Description:** The Deal Detail drawer shows the clicked deal's info.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle.
**Test Steps:**
1. The drawer shows the DEAL INFO and COMPANY INFO sections.
   → Expected: both section headings are visible in the drawer (opened from the first row in Setup).
2. The drawer reflects the clicked deal (its company/domain text appears).
   → Expected: a token from the row's DOMAIN cell appears inside the Deal Detail dialog.
**Teardown:** none — read-only.
**Expected (overall):** the drawer shows the deal that was clicked, not a blank shell.
**Note:** PASSED — verified 2026-10-14 (TC 12060236). Negative/Idempotency: N/A — read-only.

#### PARTNER_UI_MY_PIPELINE_035
**Test Description:** Pagination — page 2 loads a different set of deals.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle. More than one page of deals (All > 20); otherwise the TC reports BLOCKED.
**Test Steps:**
1. Jump to page 2 → a new page of deals loads.
   → Expected: via the "Go to page" input, the first row changes and rows still render.
2. Page 2's first deal differs from page 1.
   → Expected: page-2 first Deal ID ≠ page-1 first Deal ID.
**Teardown:** none — read-only.
**Expected (overall):** paging through the pipeline loads new rows.
**Note:** PASSED — verified 2026-10-14 (TC 12060238). Footer: "Showing 1 - 20 of 102 | 20 / page | 1..6 | Go to page". Negative/Idempotency: N/A — read-only.

#### PARTNER_UI_MY_PIPELINE_036
**Test Description:** Each deal row's DEAL TYPE / ESTIMATED ACV / STATUS are well-formed.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle.
**Test Steps:** (one step per row, first ≤ 5 rows; failures collected)
1..N. Row i: DEAL TYPE / ESTIMATED ACV / STATUS are valid.
   → Expected: DEAL TYPE ∈ Referral/Reseller/Co-sell; ESTIMATED ACV contains an amount; STATUS ∈ Pending/Approved/Won/Lost/Expired/In Progress/Registered.
**Teardown:** none — read-only.
**Expected (overall):** the typed columns render valid values on every row.
**Note:** PASSED 2026-11-04 (TC 12060236): 'rejected' added to the known statuses — the pipeline got its own Rejected stage on 2026-11-03. PASSED — verified 2026-10-14 (TC 12060239). Soft-collect (`soft=gaps`) so one bad row never hides others. Negative/Idempotency: N/A — read-only.

#### PARTNER_UI_MY_PIPELINE_037
**Test Description:** A zero-count stage shows the "No deals found" empty state.
**Setup (precondition):** Log in once as the shared channel-partner user (a partner WITH deals — 102 live on 2026-10-02); open `/deals` via the shell, wait for the "Deal Pipeline" READY_MARKER and for the deals list to settle.
**Test Steps:**
1. Find a stage with a zero deal count.
   → Expected: a stage button shows 0 (e.g. In Progress / Lost / Expired).
2. Switching to it shows the 'No deals found' empty state.
   → Expected: the empty-state message is visible.
3. No deal data rows are listed under the empty stage.
   → Expected: 0 rows carrying a "D#…" Deal ID (the single placeholder row is the empty-state message).
**Teardown:** none — read-only.
**Expected (overall):** an empty stage renders a clear empty state, no stale rows.
**Note:** PASSED — verified 2026-10-14 (TC 12060240). Negative/Idempotency: N/A — read-only.

- PARTNER_UI_MY_PIPELINE_038 — BLOCKED (reseller self-confirms Won without SA approval: the partner's Deal actions menu offers only View details / Request extension and the deal drawer has no Won / close control; verified 2026-10-23)

#### PARTNER_UI_MY_PIPELINE_039
**Test Description:** A reseller's pipeline cards carry the RESELLER billing tag (PRD §3 Scenario B, §4.5) — on the dashboard's Pipeline Snapshot and in the Deals list.
**Setup (precondition):** Shared partner whose type maps to Reseller deals (`utils.partner_rules`), else BLOCKED. Read-only.
**Test Steps:**
1. Every Pipeline Snapshot card carries a deal-type tag; RESELLER shows.
   → Expected: as many REFERRAL / RESELLER / CO-SELL tags as cards; at least one RESELLER.
2. The Deals list (stage Won) shows RESELLER in DEAL TYPE.
   → Expected: every DEAL TYPE is a known tag; at least one RESELLER row. (Won fits one page and holds the reseller deals the UI E2E journey wins — "All" is not sorted by creation, so its page 1 may hold none.)
**Expected (overall):** a reseller deal is visibly tagged as such wherever the pipeline shows it.
**Note:** PASSED 2026-10-23 (TC 12060239: 9 snapshot cards all tagged, RESELLER present; Won list has RESELLER rows). Observed the same day: the Pipeline Snapshot was redesigned — one column per stage (PENDING 129 · APPROVED 4 · IN PROGRESS 0 · WON 13), three cards each + "Show all (N)".
#### PARTNER_UI_MY_PIPELINE_040
**Test Description:** The Deals page's three views (List / Grid / Board) show the same pipeline. The view is kept in the URL (`?view=grid|board`), so a reload stays on it. Board view has no stage tabs: an "N deals" total, one column per open stage and a "Closed: Rejected n Lost n Expired n" footer.
**Setup (precondition):** The channel partner on /deals (List view).
**Test Steps:**
1. List view is the default: the table and the stage tabs.
   → Expected: "List view" selected; the table shows; All (N) read with every stage tab's count.
2. Grid view → one card per deal, first page.
   → Expected: `?view=grid`; "Grid view" selected; min(20, N) cards.
3. Board view → its total, columns and 'Closed:' equal the stage tabs.
   → Expected: `?view=board`; "N deals" = All (N); PENDING / APPROVED / IN PROGRESS / WON and Rejected / Lost / Expired = their tab counts.
4. A reload stays on Board view.
   → Expected: still `?view=board`, same "N deals".
5. List view → back to the table.
   → Expected: "List view" selected, the table shows, All (N) unchanged.
**Expected (overall):** switching views never changes what the pipeline holds.
**Note:** PASSED 2026-10-30 (TC 12060240) — 177 deals: Pending 140, Approved 6, In Progress 0, Won 20, Rejected 5, Lost 6, Expired 0 in every view.
#### PARTNER_UI_MY_PIPELINE_041
**Test Description:** Board view: each column shows its first cards plus "Show N more", which add up to the column count, all as `GET …/partner/portal/deals/board?perColumn=5` returns; "Show N more" loads more cards and the total stays.
**Setup (precondition):** The channel partner opens /deals?view=board; the board response is captured.
**Test Steps:**
1. Each column: cards shown + 'Show N more' = its count = the API.
   → Expected: count = API count; cards shown = API deals (≤ 5); cards + more = count.
2. 'Show N more' loads more cards, the total stays.
   → Expected: the first column with more grows; cards + more still = its count.
**Expected (overall):** the board never loses or invents deals.
**Note:** PASSED 2026-11-01 (TC 12060241) — Pending 5 + 135 → 25 + 115, Approved 5 + 1, Won 5 + 15. Cards are counted by their deal-type tag (older cards print a date, not "N days ago").
#### PARTNER_UI_MY_PIPELINE_042
**Test Description:** Group By Status / Deal Type / Tier keeps every deal and puts equal values next to each other (no group headers), written to the URL (`?group=status|dealType|tier`); None returns to the plain list.
**Setup (precondition):** The channel partner on /deals.
**Test Steps:**
1. Group By Status.
   → Expected: `?group=status`; total unchanged; STATUS forms blocks on page 1.
2. Group By Deal Type.
   → Expected: `?group=dealType`; total unchanged; DEAL TYPE forms blocks.
3. Group By Tier.
   → Expected: `?group=tier`; total unchanged (the table has no tier column to check blocks on).
4. Group By None → back to the plain list.
   → Expected: no `?group=`; total unchanged.
**Expected (overall):** grouping reorders, never filters.
**Note:** PASSED 2026-11-01 (TC 12060242) — 177 deals in every grouping.
#### PARTNER_UI_MY_PIPELINE_043
**Test Description:** The four summary cards on Deals equal `GET …/partner/portal/deals/stats`: Total Estimated ACV (Won) ↔ wonEstimatedAcvCents, Pending approval ↔ byStatus.registered, Won ↔ wonCount, Conflict detected ↔ conflictedCount.
**Setup (precondition):** The channel partner opens /deals; the stats response is captured.
**Test Steps:**
1. Total Est. ACV (Won) / Pending approval / Won / Conflict = the API.
   → Expected: each card equals its field (the ACV as the value OR value / 100 — see COMMISSIONS_013 on units).
**Expected (overall):** the cards show the pipeline's real numbers.
**Note:** PASSED 2026-11-01 (TC 12060243) — $5,040,804 / 140 / 20 / 1.
#### PARTNER_UI_MY_PIPELINE_044
**Test Description:** Column sorting both ways (server-side: `?sort=<key>:<dir>`, `aria-sort` on the header, the request sends `sort=prospectName|updatedAt:<dir>`), the 50-per-page size and the last page.
**Setup (precondition):** The channel partner on /deals (177 deals).
**Test Steps:**
1. COMPANY: ascending, then descending.
   → Expected: `?sort=company:asc|desc`; aria-sort ascending / descending; page 1 in order (case-insensitive / locale order); and page 1 asc + page 1 desc agree on ONE case-insensitive order — no name on desc page 1 sorts before the last name of asc page 1, none on asc page 1 after the last name of desc page 1.
2. LAST UPDATED: ascending, then descending.
   → Expected: `?sort=lastUpdated:asc|desc`; page-1 dates in order.
3. 50 / page → 50 deals on page 1.
   → Expected: 50 rows; "1 - 50 of N".
4. Go to the last page → it ends at the total.
   → Expected: range ends at N; N − 50 × (pages − 1) rows.
**Expected (overall):** sorting orders the whole list like a person reads it; paging covers every deal.
**Note:** FAILED 2026-11-01 (TC 12060244, **BUG-UI-043**) on step 1 only: COMPANY sorts CASE-SENSITIVELY (code-point order) — descending lists every lowercase name ("vinhome" … "aaa") before "Vinfast"; ascending puts "BU", "Dell3", "Green SM" before "aaa", "abc", "dell" (the API itself returns that order for `sort=prospectName:desc`). The Team page sorts case-insensitively. Steps 2–4 PASS. A first version read the table while it was still repainting after a re-sort (old first rows on top) — the page object now waits for the sorted response and for the rows to stop changing. 2026-11-02 (run_20261102_130335) the TC PASSED although the bug was still there — a FALSE GREEN: a new deal pushed "Vinfast" to page 2, so asc page 1 was all capitalised ("123123" … "Phat Dat Computer 93d004") and desc page 1 all lower-case ("vinhome" … "aaa"), and each page is in order on its own. The cross-page check added to step 1 catches it from those same two pages ("aaa", "ab", "abc", "dell" sort before "Phat Dat…"; "BU", "Dell3" … after "aaa"), whatever page the names fall on.
#### PARTNER_UI_MY_PIPELINE_045
**Test Description:** Each deal's ⋮ menu fits its status: on every non-empty stage "View details" opens that deal; "Request extension" asks SA to extend the deal's PROTECTION (PRD §5.2 / OQ-20 — manual extension after a hard expiry), so a closed deal (Won, Lost, Rejected) must not offer it. Read-only: the extension request is never opened.
**Setup (precondition):** The channel partner on /deals; stages with ≥ 1 deal.
**Test Steps:**
1–N. Per non-empty stage: the ⋮ menu fits the status.
   → Expected: "View details" offered and opens the row's deal; on Won / Lost / Rejected, no "Request extension".
**Expected (overall):** the menu only offers what makes sense for the deal.
**Note:** FAILED 2026-11-01 (TC 12060245, **BUG-UI-044**): every status — Pending, Approved, Won, Lost, Rejected — offers "View details" + "Request extension"; "View details" opens the right deal everywhere. The expectation on closed deals is read from PRD §5.2 (protection extension); to be confirmed by product.

#### PARTNER_UI_MY_PIPELINE_046
**Test Description:** Requirement 13.1 (Published Plan Selection): the Register-a-Deal wizard's Plan dropdown (step 2) lists the catalog's published standard plans (starter / pro / enterprise) — none missing, none extra.
**Setup (precondition):** The published standard plans read from the SA catalog (`GET /sa-plans-api/v1/billing-plans?status=published`); the shared Channel partner's portal session.
**Test Steps:**
1. Open Deals → Register a deal; fill step 1 (company, domain, first country, contact) → Next.
   → Expected: step 2 of 3.
2. Open the Plan dropdown.
   → Expected: one option per published standard plan (matched by display name), no other option.
**Expected (overall):** a partner can only pick a published standard plan.
**Note:** PASSED 2026-11-04 (TC 12060246, run_20261104_154321): 3 options = Enterprise Test New (v3), QA Pro Monthly Oct27, Testing (v3). Read-only (nothing submitted): negative / idempotency N/A — the API twin PARTNER_API_PARTNER_PORTAL_014 covers draft / archived plans. The plan is chosen at the wizard's Plan step — an existing SA-made plan or Custom mode (team, 2026-11-04; the requirement file's 13.1 wording "after Won" is outdated — `PRD_CHANGES_vi.md` D5). Custom mode belongs to 13.2 / 13.3 (M5), not covered here.
### UI · PARTNER_PORTAL_SHELL

#### PARTNER_UI_PARTNER_PORTAL_SHELL_001
**Test Description:** Open every primary nav route of the partner portal shell and confirm each page's content module renders (correct page content shown, no micro-frontend error). One looping test walks all pages via direct URL and soft-collects failures → a single verdict naming any bad page.
**Setup (precondition):** Log in once as the configured channel-partner user (session-cached partner UI login). Warm up the SPA (open Dashboard once) so the first page in the loop isn't charged the one-off bootstrap.
**Test Steps:** (each page = one `page.goto(route)`; wait for its READY_MARKER in `<main>` — fast-fail on the "Something went wrong" MFE panel — **then** assert the content loaded: no "Failed to load"/"Please refresh and try again" banner in `<main>`) — primary nav re-verified live 2026-09-30:
1. Dashboard → `/dashboard` → Expected: title **"Tier & Performance"** visible + no error banner. → **PASS**
2. Deals → `/deals` → Expected: **"Deal Pipeline"** visible + no error banner. → **PASS**
3. Commissions → `/commissions` → Expected: **"Commissions"** visible + no error banner. → **PASS**
4. Team → `/team` (was Directory `/directory`, renamed 2026-10-22; the old route redirects) → Expected: **"Team"** visible + no error banner. → **PASS**
5. Resources → `/resources` → Expected: **"Resources"** visible + no error banner. → **PASS**
**Expected (overall):** All 5 primary pages render their module AND their content (no MFE panel, no content-load error banner); a broken page fast-fails naming which one.
**Note:** PASSED — verified 2026-09-30 (TC 12060101), 5/5 pages. **My Apps removed (2026-09-30):** the portal no longer has a "My Apps" nav item and `/apps` renders a 404 page, so the section was dropped from the test (BUG-UI-001 — My Apps "Failed to load your apps" — is moot/closable). The readiness check keeps the content-error-banner assertion after the marker (marker-only gave a FALSE PASS when the heading rendered but data failed). **Plan-vs-live mapping:** the plan named "My Pipeline / My Clients / Training", but the live primary nav is Dashboard / Deals / Commissions / Directory / Resources ("My Pipeline" = the Deals page, title "Deal Pipeline"). Negative counterpart: N/A (page-load smoke has no invalid-input surface; broken-page/content-error cases are built in). Idempotency: N/A (read-only navigation).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_002
**Test Description:** Open the partner portal at a common mobile viewport (375×812) and confirm the shell stays usable on every primary nav page — the section renders, the sidebar nav stays reachable, and the layout does NOT overflow horizontally (no content cut off / sideways scroll) — then tap a sidebar link to prove mobile navigation works. One looping test soft-collects per-page failures → single verdict.
**Setup (precondition):** Log in once as the configured channel-partner user; resize the page to 375×812; warm up the SPA (open Dashboard once).
**Test Steps:** (per page at mobile width: shell READY_MARKER visible + ≥1 nav link visible + horizontal overflow ≤ 5px scrollbar allowance) — re-verified live 2026-09-30:
1. Dashboard `/dashboard` → Expected: renders, nav reachable, no h-overflow. → **PASS**
2. Deals `/deals` → Expected: no h-overflow. → **PASS** (was +162px on 2026-07-24 — fixed).
3. Commissions `/commissions` → Expected: no h-overflow. → **PASS**
4. Directory `/directory` → Expected: no h-overflow. → **FAILS** — overflows the 375px viewport by **+93px**: the "Invite User" button sticks out 93px and the member table (MEMBER / ROLE / STATUS / LAST LOGIN) is ~607px wider than the viewport with no horizontal scroll container, so the whole page scrolls sideways (`scrollWidth` 468 vs 375).
5. Resources `/resources` → Expected: no h-overflow. → **PASS**
6. Open the top bar's ☰ "Open menu" (the sidebar is off-canvas at 375px), tap the Commissions link → Commissions routes + renders. → **PASS** (mobile nav is usable).
**Expected (overall):** Every primary page fits the mobile viewport (no horizontal overflow) with the nav reachable; tapping nav routes correctly.
**Note:** PASSED 2026-11-03 (TC 12060102) — all 5 pages fit 375px (/deals and /commissions included, so BUG-UI-002 and BUG-UI-022 no longer reproduce). Step 6 now opens the ☰ "Open menu" first: the sidebar became off-canvas on mobile and the direct tap timed out (element not visible). Earlier: FAILED 2026-10-22 — after the Deals/Commissions redesign, /deals overflows 375px by +239px (**BUG-UI-002 reopened**) and /commissions by +210px (**BUG-UI-022**); Dashboard, Team and Resources fit. Earlier: PASSED — re-verified 2026-10-09 and 2026-10-14 (TC 12060102): `/directory` now fits the mobile viewport, so the `be_gap` marker was removed (2026-10-13) and the TC is back inside the merge gate. History below. Previously FAILED by design — verified 2026-09-30. 4/5 pages fit + mobile nav works; **only `/directory` overflows (+93px)** = responsive-layout defect (**confirm with FE**; tracked as **BUG-UI-013** — BUG-UI-010 covered the same defect and was closed 2026-10-08, so the live row is 013; distinct from BUG-UI-002, which was Deals and is fixed). **My Apps removed (2026-09-30):** no nav item, `/apps` → 404, so it was dropped from the test. Negative counterpart: N/A (a responsive smoke has no invalid-input surface; the "layout doesn't fit" case is exactly what it checks). Idempotency: N/A (read-only navigation/resize).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_003
**Note (BLOCKED):** Dual-account partner switching between **Pack** and **Channel** dashboards. Cannot automate — the feature and the test data do not exist on staging (verified live 2026-07-24): (a) **no account-switcher control** in the portal shell — the header "Select" is the tier badge (tier=`select`), not an account switcher, and the profile menu only offers Profile/Logout; (b) the logged-in partner is a **single account** — `GET /v1/partner/auth/me` returns one `partnerId` with `type:"channel"`, `tier:"select"`, no accounts array; (c) **no "Pack" concept** — the partner `type` enum is channel/referral/msp/system_integrator (no "pack"), so a Pack↔Channel dual-account cannot even be represented. Unblock when BE ships multi-account membership (one user → a Pack + a Channel account) + a shell account switcher, AND a dual-account test partner is provisioned.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_004
**Test Description:** The header language switch (EN ↔ Tiếng Việt) translates every portal page and survives a reload. The choice is kept in the browser (localStorage `pp_lang`) and mirrored on `<html lang>`.
**Setup (precondition):** The channel partner signed in (fresh session), portal in English.
**Test Steps:**
1. The portal starts in English.
   → Expected: `<html lang>` = en; the Dashboard title reads "Dashboard".
2. Choose Tiếng Việt → every page is in Vietnamese.
   → Expected: `<html lang>` = vi, stored choice vi; titles: /dashboard "Tổng quan", /deals "Danh sách giao dịch", /commissions "Hoa hồng", /clients "Khách hàng của tôi", /team "Nhóm", /resources "Tài nguyên", /profile "Hồ sơ".
3. A reload keeps Tiếng Việt.
   → Expected: the Dashboard title is still "Tổng quan"; `<html lang>` = vi.
4. Choose English → back to English, kept after a reload.
   → Expected: `<html lang>` = en; /deals reads "Deal Pipeline".
**Expected (overall):** the language switch translates the whole portal and is remembered.
**Note:** PASSED 2026-10-30 (TC 12060104). Each page is opened only once the network is quiet: a full reload while the language click's token refresh was still in flight signed the session out (first run) — a person never navigates within milliseconds of a click. Cleanup puts English back even on failure.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_005
**Test Description:** Logout from the avatar menu ends the session: the login screen shows, browser Back does not bring a portal page back, and no page opens by URL without a new login — with no portal data served after logout.
**Setup (precondition):** The channel partner signed in; /dashboard then /deals opened, so Back after Logout lands on a portal page (from a single page, Back leaves the site).
**Test Steps:**
1. The avatar menu offers Profile and Logout.
   → Expected: menu items = Profile, Logout.
2. Logout → the login screen.
   → Expected: on /login; the session token (sessionStorage `pp_refresh_token`) is gone.
3. Browser Back shows no portal data and returns to the login screen.
   → Expected: no 2xx from …/partner/portal|directory/…; back on /login.
4. Opening a page by URL asks for a login again.
   → Expected: /dashboard and /deals → /login; still no portal data served.
**Expected (overall):** after Logout nothing of the portal is reachable without signing in again.
**Note:** PASSED 2026-10-30 (TC 12060105).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_006
**Test Description:** The Profile page (avatar menu → Profile) shows the signed-in account exactly as `GET …/partner/auth/me` returns it.
**Setup (precondition):** The channel partner signed in; /profile opened while its `GET …/auth/me` is captured.
**Test Steps:**
1. Name, email and tier badge match the account.
   → Expected: "firstName lastName", email, "<Tier> Partner" in the identity card.
2. Partner ID / Partner Name / Role / Type match the account.
   → Expected: partnerId, partnerName, role (admin → Admin), type (channel → Channel).
3. The 2FA card reflects the account's enrolment.
   → Expected: "Enabled" when `mfaEnrolled` is true.
**Expected (overall):** the profile shows the right account.
**Note:** PASSED 2026-10-30 (TC 12060106).
#### PARTNER_UI_PARTNER_PORTAL_SHELL_007
**Test Description:** An unknown portal URL shows the 404 page ("404 — The page you are looking for does not exist." + Back, no portal sidebar), and its Back button returns to the page the user came from, still signed in.
**Setup (precondition):** The channel partner signed in, on /dashboard.
**Test Steps:**
1. An unknown URL shows the 404 page, no portal content.
   → Expected: the 404 message; no sidebar; not signed out.
2. Back returns to the page before, still signed in.
   → Expected: /dashboard renders; not on /login.
**Expected (overall):** a mistyped link is handled and the user gets back where they were.
**Note:** PASSED 2026-11-01 (TC 12060107). Back is clicked once the 404 page is quiet: it refreshes the session after its text shows, and leaving during that single-use token refresh dropped the session (first runs; same race as SHELL_004). A nested unknown path under a section (/deals/xyz/abc) renders that section, not the 404 page.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_008
**Test Description:** The portal sidebar starts collapsed (icons only, each still named for screen readers), expands to show the labels, navigates from either state and collapses back.
**Setup (precondition):** The channel partner signed in, on /dashboard.
**Test Steps:**
1. Starts collapsed: icons only, each still named, "Expand sidebar".
   → Expected: `data-state` collapsed; 48 px wide; no labels shown; the 6 links are named Dashboard / Deals / Commissions / My Clients / Team / Resources; an "Expand sidebar" button.
2. Expand → labels shown, 240 px, page pushed aside, "Collapse sidebar".
   → Expected: `data-state` expanded; 240 px; the 6 labels shown; the page starts at or right of 240 px (not covered); a "Collapse sidebar" button.
3. Click the "Commissions" label.
   → Expected: /commissions opens, its item is marked current (`aria-current=page`), title "Commissions".
4. Collapse → icons again; click the "Deals" icon.
   → Expected: collapsed, 48 px; /deals opens and is marked current.
**Expected (overall):** the sidebar works collapsed and expanded.
**Note:** PASS 2026-11-02 (TC 12060108). Probed the same day: the expanded sidebar closes again after a nav click and on reload (the state is not kept) — the TC re-opens it before collapsing.
#### PARTNER_UI_PARTNER_PORTAL_SHELL_009
**Test Description:** Dark mode switched on at the sign-in page survives a reload and the sign-in, and switches back to light. The switch lives on the sign-in page only (none in the signed-in header or Profile); the choice is kept in this browser (localStorage `theme_mode`, class on `<html>`).
**Setup (precondition):** A fresh, signed-out browser (shared channel account + 2FA for step 4).
**Test Steps:**
1. The sign-in page starts light.
   → Expected: `<html>` light; white background; a "Switch to dark mode" button.
2. "Switch to dark mode".
   → Expected: `<html>` dark; dark background; `theme_mode` = dark; the button now reads "Switch to light mode".
3. Reload.
   → Expected: still dark.
4. Sign in (+ 2FA).
   → Expected: the Dashboard is dark too.
5. Logout → "Switch to light mode" → reload.
   → Expected: light again, white background, `theme_mode` = light.
**Teardown:** `theme_mode` is set back to light even when a step fails.
**Expected (overall):** the theme choice sticks across reloads and the sign-in.
**Note:** PASS 2026-11-02 (TC 12060109). A signed-in user cannot change the theme without logging out (no switch inside the portal) — observed, not asserted; ask product whether a switch belongs in the header / Profile.
### UI · PARTNER_TEAM

**Correction (2026-07-30):** the partner portal nav has **6 items** — Dashboard, Deals, Commissions, **Directory**, Resources, My Apps (**update 2026-09-30:** My Apps removed → 5 items). An earlier note here wrongly said "5 nav / no team UI" — that was a false negative from a too-short probe wait (see the `probe-mfe-with-long-wait` learning). `/directory` IS the partner team-members page.
#### PARTNER_UI_PARTNER_TEAM_001
**Test Description:** Invite a partner team member from Team → "Add member": the dialog asks email + name + role and no password (the member sets it from the emailed one-time link), the invite is sent, the member is listed PENDING with its role, and "Cancel invitation" removes it again.
**Setup (precondition):** Log in as the channel-partner user (stgpartners, 2FA); open the Team page (`/team`) and wait for the "Team" READY_MARKER.
**Test Steps:**
1. The member table + "Add member" render.
   → Expected: MEMBER / ROLE / STATUS / EMAIL / LAST ACTIVITY columns + the "Add member" button.
2. The dialog asks email + name + role, no password, and explains the link.
   → Expected: Email*, First name*, Last name*, Role (default "Viewer"); NO password field; the note "We'll email them a link to set their own password. It's valid for 72 hours and works once."
3. Send Invite.
   → Expected: `POST /v1/partner/directory/users` 2xx; toast "Invitation sent to <email>. The link expires in 3 days."
4. Search the member.
   → Expected: listed with role VIEWER, status PENDING.
5. ⋮ → Cancel invitation.
   → Expected: the member is gone from the list.
**Teardown:** if a step failed before step 5, the invitation is cancelled (SA API `…/cancel-invitation`, else the row menu).
**Expected (overall):** the invitation is created with the role, shows as PENDING, and can be withdrawn.
**Note:** PASS 2026-11-02 (TC 12060601) — rewritten for the emailed-link invite flow (2026-11-01): until then the dialog had a temporary-password field and showed a "User invited" one-time credential, and the member was created Active and could never be removed (each run leaked one member). Now the run leaves nothing behind. Portal invites are NOT hit by the SA-side invite rate limit (429 `invite_rate_limited`, 2026-11-02).
- PARTNER_UI_PARTNER_TEAM_002 — BLOCKED (create campaign referral link: no referral-link UI found on `/directory`; feature not located on the partner portal — recheck if/when a referral-link area ships)
- PARTNER_UI_PARTNER_TEAM_003 — BLOCKED (copy referral link: same — no referral-link UI found)
#### PARTNER_UI_PARTNER_TEAM_004
**Test Description:** The three summary cards on `/team` ("Team members", "Active members", "Pending invitations") are counts of the list below them.
**Setup (precondition):** Shared Channel partner admin (`PARTNER_CHANNEL_*`) on `/team`. Read-only.
**Test Steps:**
1. Read the three summary cards.
   → Expected: each shows a number.
2. Compare "Team members" with the list's own total (pager "Showing … of N", no filter).
   → Expected: equal.
3. Filter the list by Status = Active, Pending, Deactivated in turn and read each total.
   → Expected: "Active members" = Active total; "Pending invitations" = Pending total; Active + Pending + Deactivated = "Team members".
**Teardown:** none.
**Expected (overall):** the cards never disagree with the list.
**Note:** PASS 2026-10-28. The cards load from their own request and can trail the table — the page object polls them.

#### PARTNER_UI_PARTNER_TEAM_005
**Test Description:** Group By, Filter and Search narrow the member list correctly; a search with no match shows the empty state.
**Setup (precondition):** As _004. Read-only.
**Test Steps:**
1. Group By = Role.
   → Expected: on page 1 each role forms one block (this build orders the rows; it draws no group headers).
2. Group By = Status.
   → Expected: each status forms one block.
3. Filter Status = Deactivated, then (fresh view) Role = Admin.
   → Expected: every row is DEACTIVATED / every row is ADMIN.
4. Search the admin's own email, then the name on that row.
   → Expected: the email search returns exactly that member; every row of the name search contains the name, the member among them.
5. Search a string no member has.
   → Expected: "No matching members" empty state, 0 rows.
**Teardown:** none.
**Expected (overall):** every view control narrows the list to what it says.
**Note:** PASS 2026-10-28. Group By only orders the rows (no group headers on this build). The "No matching members" empty state renders as a table row, so member rows are counted as rows carrying an email. Filter Status = Deactivated maps to `?status=suspended`.

#### PARTNER_UI_PARTNER_TEAM_006
**Test Description:** A member's ⋮ "Member actions" menu offers the actions its state allows, and the admin cannot disable themselves.
**Setup (precondition):** As _004. Read-only; a deactivated member is created through the SA API only when the partner has none; the partner must have a PENDING or INVITE EXPIRED invitation.
**Test Steps:**
1. Open the menu of an active member (not the admin).
   → Expected: View details / Reset Password / Unlock / Disable.
2. Open the menu of a deactivated member.
   → Expected: View details / Reset Password / Unlock / Enable.
3. Open the menu of an invitation (status PENDING or INVITE EXPIRED; Filter → Pending first).
   → Expected: View details / Resend invitation ("Resend in Ns" during its 1-minute cooldown) / Cancel invitation — no Reset Password / Unlock / Disable.
4. Open the menu of the signed-in admin's own row.
   → Expected: View details / Reset Password / Unlock — no Disable, no Enable.
**Teardown:** none.
**Expected (overall):** actions follow the member's state; no self-lockout.
**Note:** PASS 2026-11-02 (TC 12060606) with step 3 added for the emailed-link invite flow. Earlier: PASS 2026-10-28.

#### PARTNER_UI_PARTNER_TEAM_007
**Test Description:** The admin disables a member (reason required) and re-enables it (reason optional); the member's access follows.
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password) — it signs in. Its row is found with Search.
**Test Steps:**
1. ⋮ → Disable, leave the reason empty.
   → Expected: "Disable User" stays disabled.
2. Type a reason, confirm.
   → Expected: the row reads DEACTIVATED; "Active members" drops by 1.
3. The member signs in.
   → Expected: refused (4xx, "Account is not active…").
4. ⋮ → Enable with no reason, confirm; the member signs in.
   → Expected: "Enable User" is clickable without a reason; the row reads ACTIVE; "Active members" back to the start value; sign-in 200.
**Teardown:** none (the member is re-enabled by the TC; any later TC resets it anyway).
**Expected (overall):** disable/enable from the Team page take effect at once.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-28. A disabled member's login answers 400 "Account is not active. Contact your programme manager."

#### PARTNER_UI_PARTNER_TEAM_008
**Test Description:** The admin resets a member's password: a confirm step, then the new temporary password shown once; the old password stops working.
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password); it signs in with the password SA just set.
**Test Steps:**
1. ⋮ → Reset Password → confirm.
   → Expected: a dialog shows the new temporary password once ("Copy it now — it won't be shown again"); it differs from the old one.
2. Sign in with the old password.
   → Expected: refused (4xx).
3. Sign in with the new password.
   → Expected: 200.
**Teardown:** none (the next TC using the member resets it).
**Expected (overall):** a reset hands the admin a working new password and retires the old one.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-28.

#### PARTNER_UI_PARTNER_TEAM_009
**Test Description:** Add member (Invite a User) refuses bad input — and tells the admin why.
**Setup (precondition):** As _004. Step 3 soft-collects.
**Test Steps:**
1. Open Add member, Send Invite with every field empty.
   → Expected: no request is sent; the Email field reports it is required.
2. Email "not-an-email", Send Invite.
   → Expected: no request is sent; the Email field explains the format.
3. An email that is already a member (the admin's own), Send Invite.
   → Expected: refused (4xx) AND an error message is shown.
**Teardown:** none.
**Expected (overall):** no bad member is created and the admin always sees why.
**Note:** PASS 2026-11-02 (TC 12060609): step 3 answers 409 "This email cannot be invited." and the dialog shows "This email can't be invited." under Email plus a toast — **BUG-UI-037** closed. The old step 3 (temporary password under 8 characters, **BUG-UI-036**) went with the password field (2026-11-01). Earlier: FAIL 2026-10-28 on the two message-less refusals.

#### PARTNER_UI_PARTNER_TEAM_010
**Test Description:** Reset Password opened from the Member details drawer works in ONE click — the confirm dialog must sit on top of the drawer (BUG-UI-038).
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password); it signs in; its row found with Search. Steps 2–3 soft-collect.
**Test Steps:**
1. ⋮ → View details.
   → Expected: the "Member" drawer opens for that member.
2. The drawer's own ⋮ → Reset Password.
   → Expected: the confirm dialog's "Reset Password" button is the topmost element at its centre (nothing — e.g. the drawer overlay — covers it).
3. ONE real mouse click at that button (a coordinate click, not Playwright's actionability-waiting click, which would mask an overlay).
   → Expected: the one-time temporary password is shown — no second click needed.
4. Sign in with the old password, then the new one.
   → Expected: old refused (4xx); new 200.
**Teardown:** none (the next TC using the member resets it).
**Expected (overall):** drawer actions behave like row actions — one click.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-28 in automation (Chromium): the drawer closes before the confirm opens, so the defect of **BUG-UI-038** (manual repro on Edge the same day: dialog under the drawer overlay, 2 clicks needed) is NOT reproduced here. The TC is the regression net for it; the bug's trigger condition (how the drawer was opened, click speed, OS/browser zoom) is still being collected.

#### PARTNER_UI_PARTNER_TEAM_011
**Test Description:** A non-admin member (Viewer) cannot manage the team.
**Setup (precondition):** The fixed Viewer (`PARTNER_VIEWER_*`, a member of the shared Channel partner) signs in to the portal in its own browser (BLOCKED when not configured).
**Test Steps:**
1. Open /team.
   → Expected: "Admin access required — Only partner admins can manage team members."
2. Look for Add member and member actions.
   → Expected: No "Add member" button; no ⋮ member actions.
**Teardown:** None (throwaway member stays).
**Expected (overall):** Team management is admin-only.
**Note:** PASS 2026-11-02 on the fixed Viewer (was a throwaway Viewer until the invite flow moved to emailed activation). The notice renders after the page's own fetch — the page object waits for it.

#### PARTNER_UI_PARTNER_TEAM_012
**Test Description:** The admin unlocks a locked-out member from the Team page.
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password), then locked out by wrong passwords (threshold measured, ≤ 8 — OQ-28); the right password is refused while locked.
**Test Steps:**
1. ⋮ → Unlock (no confirm).
   → Expected: Toast "User lockouts cleared".
2. The member signs in with the right password.
   → Expected: 200.
**Teardown:** none (the next TC using the member unlocks / resets it).
**Expected (overall):** Unlock clears a lockout at once — proven by the effect.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-29.

#### PARTNER_UI_PARTNER_TEAM_013
**Test Description:** Add member with a chosen role (Sales): the invitation is sent and the member is listed with that role, PENDING.
**Setup (precondition):** Channel admin on /team.
**Test Steps:**
1. Add member: new email + name, Role = Sales, Send Invite.
   → Expected: Role reads Sales; invite 2xx; toast "Invitation sent to <email> …".
2. Search the new member.
   → Expected: listed with role SALES, status PENDING.
**Teardown:** the invitation is cancelled (SA API `…/cancel-invitation`).
**Expected (overall):** the chosen role is the one applied.
**Note:** PASS 2026-11-02 (TC 12060613) — rewritten for the emailed-link invite flow: the admin no longer sets a password, and the member's first login needs the activation link in its mailbox (manual test). Earlier: PASS 2026-10-29. The Role combobox is opened from the keyboard (focus + Enter).

#### PARTNER_UI_PARTNER_TEAM_014
**Test Description:** Column sorting orders the member list both ways.
**Setup (precondition):** Channel admin on /team. Read-only.
**Test Steps:**
1. Click MEMBER twice.
   → Expected: aria-sort ascending then descending; page 1 names sorted A→Z then Z→A (case-insensitive).
2. Click EMAIL twice.
   → Expected: Same for emails.
**Teardown:** None.
**Expected (overall):** Every sortable column sorts both ways.
**Note:** PASS 2026-10-29. The page sorts like the browser's localeCompare (ICU): punctuation before digits before letters — e.g. "khoa.nguyen@…" before "khoa.nguyen1@…" — so the TC compares with that order, not plain string order. Sorting is client-side (no request).

#### PARTNER_UI_PARTNER_TEAM_015
**Test Description:** Paging: 20 per page, page 2, Go to page, a page past the end.
**Setup (precondition):** Channel admin on /team; the partner has > 40 members. Read-only.
**Test Steps:**
1. Read page 1.
   → Expected: "Showing 1 - 20 of N"; 20 rows.
2. Open page 2.
   → Expected: "21 - 40 of N"; no member shared with page 1.
3. Go to page 3.
   → Expected: "41 - 60 of N" (or up to N).
4. Go to page 99.
   → Expected: The last page: "… - N of N", rows = N − start + 1.
**Teardown:** None.
**Expected (overall):** Paging covers the whole list without gaps or overlaps.
**Note:** PASS 2026-10-29. Paging is client-side over ONE request of limit=100 (see TEAM_019). "Go to page" does not write the page to the URL.

#### PARTNER_UI_PARTNER_TEAM_016
**Test Description:** Combined filters (Status + Role) apply together and survive a reload.
**Setup (precondition):** Channel admin on /team. Read-only.
**Test Steps:**
1. Filter Status = Active, then Role = Admin.
   → Expected: Filter button shows 2; URL has status=active & role=admin; every row is ACTIVE and ADMIN.
2. Reload the page.
   → Expected: Same URL, filter count 2, the same rows.
**Teardown:** None.
**Expected (overall):** Filters combine and are kept in the URL.
**Note:** PASS 2026-10-29. Right after a reload the filtered view flashes its empty state before the data arrives — the page object waits for the list request.

#### PARTNER_UI_PARTNER_TEAM_017
**Test Description:** The Member details drawer shows what the API returned (deals, win rate, commission).
**Setup (precondition):** Channel admin on /team; the admin's own row (it has deals). Read-only.
**Test Steps:**
1. Open the admin's drawer; capture the deals and commissions responses it fetches.
   → Expected: Both responses captured; the drawer's Deals block is readable.
2. Compare.
   → Expected: Deals = deals total; won/closed = won / (won + lost) of the deals; Total commission = sum of the commissions' amountCents / 100.
**Teardown:** None.
**Expected (overall):** The drawer renders its data faithfully.
**Note:** PASS 2026-10-29. The drawer fetches GET …/directory/users/{id}/deals and …/commissions (limit=100 each).

#### PARTNER_UI_PARTNER_TEAM_018
**Test Description:** Disabling a member ends its open session at once.
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password), signed in on its own browser (dashboard); the admin on /team in another.
**Test Steps:**
1. The admin disables the member (with a reason).
   → Expected: Row DEACTIVATED.
2. The member opens another page.
   → Expected: It lands on the login screen.
**Teardown:** The member is re-enabled (SA API).
**Expected (overall):** A disable takes effect on sessions already open.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-29 (BLOCKED once the same day: two back-to-back logins of the same account in one 30 s TOTP window sent the same code — the portal login page object now waits for a fresh window when needed).

#### PARTNER_UI_PARTNER_TEAM_019
**Test Description:** More than 100 members: SA Members and the portal Team page still list everyone.
**Setup (precondition):** The shared channel partner (86 users on 2026-11-02); its admin, on the portal Team page, tops it up to 105 users with "Add member" invitations (pending users — no password, no activation needed). Both pages load members with ONE request of limit=100 and page in the browser (probed 2026-10-29), so a team above 100 is the case that shows whether anyone is cut off.
**Test Steps:**
1. SA → the shared partner → Members.
   → Expected: "Portal Users (N)" with N = the new total; N rows; the NEWEST invite listed (SA sorts oldest first).
2. The portal Team page, reloaded.
   → Expected: list API total = N and N rows returned; "Showing … of N"; the last page ends at N; the OLDEST member (SA's first row) is findable by search (the portal sorts newest first).
**Teardown:** every invitation the test sent is cancelled (SA API `…/cancel-invitation` — the users are removed entirely).
**Expected (overall):** No member is cut off past 100 on either side.
**Note:** FAIL 2026-11-02 (TC 12060619) — still **BUG-UI-039** (SA: "Portal Users (100)", 100 rows, the newest invite missing) and **BUG-UI-040** (portal: API total 105 but 100 rows, "of 100", last page ends at 100, the oldest member not findable). 19 invitations sent and cancelled (all 200). Redesigned the same day: the old setup (a throwaway partner + its own admin + 110 Viewers through the SA API) no longer works — the admin would have to activate from the emailed link (manual) and SA invites are rate-limited (429); portal invites are not. First FAIL 2026-10-29 with 111 users.

### UI · RESOURCES

**_001–_005 BLOCKED** (_006 — rates + territories against the API — is automated, below) — the Resources page exists but its content does not match these TCs (verified live 2026-07-29). `/resources` renders a read-only **"Commission Rates + Assigned Territories"** view (rates applicable to your tier; regions you are authorised to sell) — there is **no demo sandbox, no marketing-resource download, no co-branded pitch-deck generator, and no ROI calculator** (no action buttons at all). The demo-sandbox / marketing-assets / pitch-deck / ROI-calculator experiences these TCs describe are not implemented in this build (possibly gated to a higher tier than the test partner's Select/Registered). Re-verified 2026-10-23: unchanged — `/resources` shows only Commission Rates (Referral 4% · Reseller 10% · Co-sell 7%, 90-day clawback) and Assigned Territories.
- PARTNER_UI_RESOURCES_001 — BLOCKED (demo sandbox reset: no sandbox UI)
- PARTNER_UI_RESOURCES_002 — BLOCKED (sandbox weekly auto-reset toggle: no sandbox UI)
- PARTNER_UI_RESOURCES_003 — BLOCKED (download marketing resource: no marketing-assets UI)
- PARTNER_UI_RESOURCES_004 — BLOCKED (generate co-branded pitch deck: no generator UI)
- PARTNER_UI_RESOURCES_005 — BLOCKED (ROI calculator → prospect PDF: no calculator UI)

#### PARTNER_UI_RESOURCES_006
**Test Description:** The Resources page shows the partner's commission rates and assigned territories exactly as `GET …/partner/portal/rates` and `…/portal/territories` return them.
**Setup (precondition):** The channel partner opens /resources; both responses are captured.
**Test Steps:**
1. The rate table has its four columns.
   → Expected: Deal Type / Rate / Min ACV / Clawback Window.
2. One row per rate, each cell as the API says.
   → Expected: one row per active rate (referral → Referral, reseller → Reseller, co_sell → Co-sell); Rate = rate × 100 %; Clawback Window = clawbackWindowDays days; Min ACV "—" when minimumAcvCents is 0.
3. Assigned Territories match the API.
   → Expected: "No territories assigned…" when the API returns none, else every territory listed.
**Expected (overall):** the partner reads its real rates and territories.
**Note:** PASSED 2026-10-30 (TC 12061006) — tier Registered: Referral 5%, Reseller 10%, Co-sell 7%, clawback 90 days, no minimum; no territories. First automated Resources TC (section RESOURCES = 10).
### UI · SA_PARTNER_MODULE

#### PARTNER_UI_SA_PARTNER_MODULE_001
**Test Description:** Resolving a conflict FOR a partner, with written reasoning, saves the decision and force-rejects the competing deal (PRD §3 Scenario D, §5.2).
**Setup (precondition):** Two throwaway partners (seeded active, deleted at teardown) register the SAME prospect; both deals are registered by the QA approver (ADMIN2), so the second is flagged and the SA UI user has no interest in the conflict. The SA UI user assigns ITSELF as the flagged deal's resolver through the API (the registrant is refused: 403 "You have an interest in this conflict"). The shared partner is never touched.
**Test Steps:**
1. The flagged deal's drawer (Partners / Deals → row) shows the conflict to its resolver.
   → Expected: "You resolve this conflict" and the competing deal's partner under "Competing deals".
2. Resolve conflict → "Resolve for this partner" + written reasoning → Resolve Conflict.
   → Expected: the modal closes.
3. The decision is saved and the competing deal is rejected (SA API).
   → Expected: flagged deal `conflictStatus` = `resolved_for_partner`; `conflictResolution.decision` / `reasoning` / `resolvedBy` = the decision, the text, the SA UI user; the competing deal `rejected`.
**Teardown:** a still-registered deal is rejected; the partners are deleted.
**Expected (overall):** the SA's decision and reasoning are stored and the other party loses the deal.
**Note:** PASSED 2026-10-23 (TC 12060501). "Parties notified" is not observable here — throwaway partners have no inbox and staging sends no mail; the stored decision is what the notice is built from. The resolve modal is not reachable through role queries (located by its text). Re-scoped from BLOCKED (BUG-UI-005, fixed 2026-08-10).

#### PARTNER_UI_SA_PARTNER_MODULE_002
**Test Description:** A resolved conflict shows the prospect confirmation and the written reasoning — the evidence the decision rests on (PRD §3 Scenario D). Resolved AGAINST the flagged partner (the other branch from _001).
**Setup (precondition):** Two throwaway partners (seeded active, deleted at teardown) register the SAME prospect; both deals are registered by the QA approver (ADMIN2), so the second is flagged and the SA UI user has no interest in the conflict. The SA UI user assigns ITSELF as the flagged deal's resolver through the API (the registrant is refused: 403 "You have an interest in this conflict"). The shared partner is never touched.
**Test Steps:**
1. Resolve conflict → "Resolve against this partner" + written reasoning → Resolve Conflict.
   → Expected: flagged deal `conflictStatus` = `resolved_against_partner`.
2. The drawer (reopened) shows the decision and the written reasoning.
   → Expected: the reasoning text and a "resolved against" decision on the drawer.
3. The prospect confirmation is shown.
   → Expected: a prospect-confirmation record on the drawer.
**Teardown:** a still-registered deal is rejected; the partners are deleted.
**Expected (overall):** the decision, its reasoning and the prospect's confirmation are visible on the deal.
**Note:** FAILED 2026-10-23 (TC 12060502): steps 1–2 pass; step 3 — no prospect confirmation anywhere, and the Resolve Conflict modal has no field to capture one (only the two decision cards + reasoning) — **BUG-UI-028**. The reasoning used deliberately avoids the words the checks look for (an earlier draft passed step 3 on its own text).

#### PARTNER_UI_SA_PARTNER_MODULE_003
**Test Description:** The SA-side Partner Directory loads (stgsa SA Dashboard → Partners). Confirms the directory renders with its breadcrumb + summary stat cards, the Status/Tier filter controls + "Onboard Partner" action, and the partner table with its full column header. Read-only + empty-safe.
**Setup (precondition):** Log in as the super-admin user (stgsa); open `/partners` and wait for the "Partners" READY_MARKER in `<main>`.
**Test Steps:**
1. The directory loads with its breadcrumb + summary cards.
   → Expected: the "Directory" breadcrumb + the 4 summary cards (**Total Partners**, **Active**, **Pending Approval**, **Premier Tier**) are visible.
2. The filter controls + Onboard action are visible.
   → Expected: the **Onboard Partner** action is visible; the **Filter** button opens a popover with the **Status** and **Tier** Quick Filter groups.
3. The partner table renders (full column header; rows when present).
   → Expected: the table shows all 8 headers (PARTNER, TIER, TYPE, CONTACT, TOTAL ARR, OPEN DEALS, STATUS, JOINED); partner rows render when partners exist, otherwise the "No Data Found" empty state.
**Expected (overall):** The SA Partner Directory loads with its summary, filters, and partner table structure (data-independent).
**Note:** PASSED 2026-11-04 (TC 12060503). Since 2026-11-03 Status and Tier are "Quick Filter" groups inside the popover of the single "Filter" button (it reads "1 Filter" with the default Status = Active), no longer buttons of their own — step 2 opens it. PASSED — verified 2026-07-29 (TC 12060503). First SA_PARTNER_MODULE test — establishes the SA-side surface (stgsa SA Dashboard, super-admin) via the existing `ShellPage` + new `PartnerDirectoryPage`. Runs on the SA domain (`make_page`/`authenticated_page`), NOT the partner portal. New config section `PARTNER.ui.SA_PARTNER_MODULE = 5`. Empty-safe: verified with both 0 rows (empty state) and ≥1 partner row. Negative counterpart: N/A — read-only directory load. Idempotency: N/A. NOTE: stgsa flapped during verification (login-fail + 90 s render-timeout on 2 earlier attempts) — passed cleanly once staging stabilized; env flakiness, not a test defect.
#### PARTNER_UI_SA_PARTNER_MODULE_004
**Test Description:** The SA who created a Pending partner configures its approval chain on the detail page: from 1 approver to 2 in "Configure approval". The approver picker must offer neither the creator (the BE refuses a chain that contains the requester) nor an approver already in the chain. *Rewritten 2026-11-03: the approval chain replaces PRD B3's fixed 3-stage FSM (SA Review → Legal Countersign → Final Approval) — team decision, `PRD_CHANGES_vi.md` D1.*
**Setup (precondition):** Three SA accounts — the creator (`TEST_EMAIL`), QA approver 1 (`ADMIN2_*`), QA approver 2 (`ADMIN3_*`); without ADMIN2 + ADMIN3 → BLOCKED. A throwaway Pending partner created through the API by the creator, its chain pinned to 1 approver = ADMIN2. Soft-deleted afterwards.
**Test Steps:**
1. The creator opens the partner's detail.
   → Expected: status Pending; "0 / 1 approved"; the chain lists ADMIN2 as Pending; a **Configure** button.
2. Click **Configure**.
   → Expected: the "Configure approval" dialog says the record currently needs 1 approver.
3. Set **Required approvers** = 2 and open approver 2's picker.
   → Expected: the picker lists SA users but neither the creator nor ADMIN2 (already approver 1).
4. Pick ADMIN3 as approver 2 and click **Apply**.
   → Expected: "Result: 2 approver(s)"; the approval-config request answers 2xx with `requiredApprovers` 2 and `approvers` [ADMIN2, ADMIN3].
5. Reload the detail; read the chain through the API too.
   → Expected: "0 / 2 approved", both approvers Pending on the UI; API `requiredApprovers` 2, `approvalChain` = [ADMIN2, ADMIN3] all `pending`, status `pending`.
**Expected (overall):** the creator can set a per-record chain of N approvers, and can only pick SA users who are allowed to approve.
**Note:** FAILED 2026-11-03/04 (TC 12060504) at step 3 — **BUG-UI-048** (Open, logged 2026-11-04): approver 2's picker offers the creator ("T Trang Le"). FAILED 2026-11-03 (TC 12060504) on step 3 only — the picker offers the creator ("T Trang Le trang.le@terralogic.com"); steps 4–5 pass. Probed 2026-11-03: the picker (`<ul role=listbox>` of `<span role=option>` "name + email") searches by NAME only, and it **lists the creator** (Trang Le) — step 3. "Configure" disappears once any approver has decided. Negative: the creator-not-offered check (step 3). Idempotency: N/A (configuration, not a create).
#### PARTNER_UI_SA_PARTNER_MODULE_005
**Test Description:** On a chain of 2 approvers, the first approves in the UI — the partner stays Pending until the second one approves. *Rewritten 2026-11-03 (was the FSM "missing agreement" variant — `PRD_CHANGES_vi.md` D1).*
**Setup (precondition):** As _004 (3 SA accounts). A throwaway Pending partner whose chain is pinned to 2 approvers = [ADMIN2, ADMIN3] through the API.
**Test Steps:**
1. The creator opens the detail.
   → Expected: "0 / 2 approved"; no **Partner actions** ⋮ (the creator is never an approver).
2. ADMIN2 opens the detail → ⋮ → **Approve Partner**.
   → Expected: the menu offers Approve Partner / Reject Partner; the approve POST answers 2xx (one click, no confirm).
3. ADMIN2 reloads the detail.
   → Expected: "1 / 2 approved"; ADMIN2 Approved, ADMIN3 Pending; status still Pending; ADMIN2 has no ⋮ any more.
4. The creator reloads the detail.
   → Expected: "1 / 2 approved"; status Pending.
5. Read the partner through the API; ADMIN2 approves again (API).
   → Expected: status `pending`; decisions [approved, pending]; no `approvedAt`; the second approve answers 400 ("You have already approved this request").
**Expected (overall):** a partner is not activated until every approver in its chain has approved; an approver cannot approve twice.
**Note:** PASSED 2026-11-03 (TC 12060505). Probed 2026-11-03 (API + UI). Negative: approve again → 400 (step 5); creator's approve → 403 "You are not an approver on this request" (probed, covered by the missing ⋮ in step 1).
#### PARTNER_UI_SA_PARTNER_MODULE_006
**Test Description:** The last approver in a chain of 2 approves in the UI — the partner turns Active. *Rewritten 2026-11-03 (was the FSM "Legal countersign → Final Approval" stage — `PRD_CHANGES_vi.md` D1).*
**Setup (precondition):** As _004 (3 SA accounts). A throwaway Pending partner with a chain of [ADMIN2, ADMIN3]; ADMIN2 approves through the API.
**Test Steps:**
1. ADMIN3 opens the detail.
   → Expected: "1 / 2 approved"; ⋮ offers Approve Partner / Reject Partner.
2. ADMIN3 → ⋮ → **Approve Partner**.
   → Expected: the approve POST answers 2xx.
3. ADMIN3 reloads the detail; the creator opens it.
   → Expected: status **Active**; "2 / 2 approved"; both approvers Approved — on both views.
4. Read the partner through the API.
   → Expected: status `active`; decisions [approved, approved]; `approvedBy` = ADMIN3; `approvedAt` set.
**Expected (overall):** the last approval in the chain activates the partner.
**Note:** PASSED 2026-11-03 (TC 12060506). Probed 2026-11-03 (API + UI). Reject by an approver is covered by PARTNER_UI_SA_PARTNER_MODULE_017.
#### PARTNER_UI_SA_PARTNER_MODULE_007 — PASSED (was BUG-UI-005, fixed 2026-08-10)
**Test Description:** The SA Deal Approval Queue (stgsa `/partners/deals`, PRD §5.2) renders its shell — the **Deal Type** + **Conflicts only** filters and the deals table header — then loads its deals with no backend error. (Page redesigned 2026-08-05: status is now custom `<span>` chips **All / Pending / Approved / In Progress / Won / Expired / Lost / Rejected**; the old "All Deals / Pending Approval / Conflicts" tabs no longer exist — readiness/assertions key off the stable filters + table header, not the chips.)
**Setup (precondition):** Log in as super-admin (stgsa); open `/partners/deals` and wait for the **Deal Type** filter (queue shell) to render.
**Test Steps:**
1. The queue shell renders — filters + deals table header.
   → Expected: the **Filter** popover shows the **Deal Type** + **Conflict** Quick Filter groups; table header **DEAL ID, DOMAIN, COMPANY, PARTNER, ESTIMATED ANNUAL, USD APPROXIMATE, DEAL TYPE, PLAN, STATUS, ACTIONS** (renamed from ESTIMATED ACV + USD APPROXIMATE added, re-verified 2026-10-26). **(PASSES.)**
2. The deal list loads without a server error (waits for the async deal-list fetch to settle first).
   → Expected: no backend error; deal rows load (partners have open deals). **(FAILS.)**
**Expected (overall):** The SA deal approval queue renders and loads its deals.
**Note:** PASSED 2026-11-04 (TC 12060507). Since 2026-11-03 the filters are "Quick Filter" groups in the "Filter" popover: Deal Type, and Conflict (No conflict / Flagged / Resolved for partner / Resolved against partner), which replaced the "Conflicts only" toggle. Readiness now keys on the Filter button. PASSED — re-verified 2026-08-10 (TC 12060507, 15.3s; log: `CHECK deals load → OK (no server error)`). Previously FAILED by design (`be_gap`, **BUG-UI-005**, now Closed): the queue shell rendered but the deal-list fetch returned "Server Error — Invalid id: 'pro-v1'", so no rows loaded. BE fixed it; the `be_gap` marker was removed and this TC is back inside the merge gate. **Unblocks (re-check needed):** `PARTNER_UI_SA_PARTNER_MODULE_001`, `PARTNER_UI_SA_PARTNER_MODULE_002` and `PARTNER_UI_MY_PIPELINE_030` all name BUG-UI-005 as their block reason — their stated blocker is gone, so they are candidates to build, but each still needs its own fixture check before being called unblocked. Original gap, kept for history: real BE defect, `be_gap`, **BUG-UI-005** (re-verified 2026-08-05, TC 12060507). The queue SHELL renders (filters + 9-col header pass), but the deal-list fetch `GET /sa/deals?page=1&limit=20` returns **"Server Error — Invalid id: 'pro-v1'"** (a plan-slug used where a Mongo `_id` is expected) while `GET /sa/deals/stats` (the KPI counts) returns 200 — so the table shows **"No Data Found"** despite non-zero counts. The FE surfaces the error as a **transient toast** (easy to miss manually; visible in DevTools → Network as the 400). The test waits for the deal-list to settle before asserting, so it catches the error deterministically (an earlier version raced the async fetch and could false-PASS). Assertion ends "confirm with BE". Negative counterpart: N/A — read-only queue view. Idempotency: N/A. **Blocks (5 TC):** `PARTNER_UI_SA_PARTNER_MODULE_001`, `PARTNER_UI_SA_PARTNER_MODULE_002`, `PARTNER_UI_COMMISSIONS_003`, `PARTNER_UI_COMMISSIONS_010`, `PARTNER_UI_MY_PIPELINE_030` — all of them wait on this same BE defect, so fixing **BUG-UI-005** unblocks the whole group.

#### PARTNER_UI_SA_PARTNER_MODULE_008
**Test Description:** The SA approves a co-sell deal → approval starts the deal-protection clock (PRD §5.2).
**Setup (precondition):** A throwaway partner (seeded active, deleted at teardown); a `co_sell` deal registered by the QA approver; the deal's approval chain assigned to the SA UI user through the API.
**Test Steps:**
1. Before approval the co-sell deal's protection has not started.
   → Expected: the drawer shows a Co-sell deal and Deal Protection "Starts on approval".
2. Approve Deal.
   → Expected: the row reads APPROVED.
3. Approval started the protection clock.
   → Expected: the drawer shows "<N> days left of <N> d"; `protectionExpiresAt` = approval time + `protectionTotalDays` (±1 day).
**Teardown:** the partner is deleted.
**Expected (overall):** approving a co-sell deal starts protection.
**Note:** Changed 2026-11-05: the step "the SA can assign a BlazeUp rep" was removed — PO (Renil) stopped assigning a BlazeUp person to a co-sell deal for the revenue split; the co-sell type and flow remain (BUG-UI-029 closed). Previously FAILED 2026-10-23 (TC 12060508) on that step only — no rep-assignment control on the drawer (the only "Reassign" is for the mark-won approver) — **BUG-UI-029**. Steps 1, 3, 4 pass: "Starts on approval" → APPROVED → "60 days left of 60 d · Until 22 Dec 2026", `protectionExpiresAt` = approval + 60 d. Soft-collect.

#### PARTNER_UI_SA_PARTNER_MODULE_009
**Test Description:** SA → Partners → Commission → Rate Table: the Commission Rate Matrix shows the live rate of every tier × deal type; a cell edits in place (✕ discards, an out-of-range value is refused) and Save stores the new rate for THAT deal type, keeping the old one as `previousRate`. The original rate is restored.
**Setup (precondition):** SA UI user on stgsa. The live `select × co_sell` rate is read through the API (`GET /v1/sa/rate-table`) — a combination few deals use; it is restored in a finally.
**Test Steps:**
1. The matrix shows every tier × deal type rate of the API.
   → Expected: each cell reads the API `rate` as "<n>.0%".
2. A cell edits in place; ✕ discards, nothing is saved.
   → Expected: clicking Select × Co-Sell turns it into a number input holding the current percent; ✕ closes it; API rate unchanged.
3. An out-of-range rate (150 %) is refused.
   → Expected: API rate unchanged.
4. A valid rate → saved for that deal type; the old one kept as previousRate.
   → Expected: Save sends `POST /v1/sa/rate-table` with `dealType=co_sell`, `commissionType=co_sell`; API rate = the new value; `previousRate.rate` = the old value; the cell shows it.
**Teardown:** the rate is restored through the API; any stray `(select, co_sell, <other commissionType>)` row a wrong save created is levelled to the live rate (rate rows cannot be deleted).
**Expected (overall):** the SA can change one commission rate from the matrix, and only that rate changes.
**Note:** PASSED 2026-11-27 (run_20261127_105736), all 4 steps — BUG-UI-056 CLOSED. The Reseller column header now reads "RESELLER (WHOLESALE DISCOUNT)"; the page object matches the leading label. Earlier (FAILED — BUG-UI-056): FAILED 2026-11-06 (TC 12060509, run_20261106_195804) at step 4: Save on the **Co-Sell** column sends `commissionType: "referral"` — the BE then writes a NEW `(select, co_sell, referral)` row (the rate table went from 12 to 13 rows) instead of updating `(select, co_sell, co_sell)`, which stays at 9 %, while the cell shows the typed 10 %. Steps 1–3 pass; steps 1 and 3 soft-collect. Re-scoped 2026-11-06 from the PRD's versioned NN/EN/EE table (v1 has no lifecycle bands); was BLOCKED (config UI not deployed) until the Rate Table tab shipped. SPIFF (_010) is still not in the UI.

#### PARTNER_UI_SA_PARTNER_MODULE_010 — BLOCKED (config UI not deployed)
**Where:** stgsa → Partners → Commission → (Commission configuration → SPIFF Program). **Design:** PN020 (SPIFF section), ready-for-dev.
**Intent:** Create a SPIFF bonus programme (name, bonus %, regions, tiers, valid dates) → appears in Active SPIFF Programmes; reflected in partner commission projection.
**Block reason:** Same as _009 — the SPIFF configuration lives in the same Commission configuration view, which is not deployed on staging. Unblock when FE deploys it.
#### PARTNER_UI_SA_PARTNER_MODULE_011 — PASSED
**Test Description:** The SA Partner Programme Analytics dashboard (stgsa `/partners/analytics`, PRD §7) — funnel + KPI + tier-distribution + top-partners render and load with no backend error.
**Setup (precondition):** Log in as super-admin (stgsa); open `/partners/analytics` and wait for the "Deal Funnel" section.
**Test Steps:**
1. Summary KPI cards + Deal Funnel stages render.
   → Expected: Total Partners, Total ARR, Avg Deal Size, Win Rate, Pending Payouts, Clawback Exposure + funnel stages Registered/Approved/Closed/Won ("In Progress" became "Closed" on 2026-10-22). **(PASSES.)**
2. The Tier Distribution + Top Partners sections render.
   → Expected: Deal Funnel, Tier Distribution, Top Partners by ARR sections visible. **(PASSES.)**
3. The analytics data loads without a server error.
   → Expected: no backend error. **(PASSES.)**
**Expected (overall):** The analytics dashboard shows the funnel + KPIs + sections with data loaded.
**Note:** PASSED — re-verified 2026-10-01 (TC 12060511): data loads with no server error; **BUG-UI-006 fixed**, `be_gap` removed (TC back inside the merge gate). History: until 2026-07-29 the dashboard shell rendered (KPIs + funnel + tier distribution + top-partners all pass), but a paginated analytics query fails with **"Server Error — Invalid pagination: limit must not exceed 100"** (a backend defect: the frontend requests a page size > 100 that the API rejects). Deterministic. Assertion fails with "confirm with BE". Note the live KPI set differs slightly from the plan (Approval Rate / Avg Deal Velocity / detailed commission line-items not rendered) — the test asserts what the UI renders. Negative counterpart: N/A — read-only dashboard. Idempotency: N/A.
#### PARTNER_UI_SA_PARTNER_MODULE_012
**Test Description:** SA assigns an EXCLUSIVE territory with effective dates to a partner from stgsa → Partners → Territory → "New Territory" ("Assign Territory" dialog): an empty form is refused field by field, the assignment is saved with its dates, listed, shown on the partner's detail, and removable.
**Setup (precondition):** An Active throwaway partner seeded through the API (QA approver); super-admin on `/partners/territory`.
**Test Steps:**
1. The Territory page renders its cards, table and New Territory.
   → Expected: cards Total Territories / Exclusive / Preferred / Countries Covered; headers PARTNER / LABEL / COUNTRIES / VERTICALS / EXCLUSIVITY / DATE RANGE.
2. New Territory → submit the empty form.
   → Expected: no request; "Required" under Partner and Label; "Select at least one country".
3. Partner + a unique label + Vietnam + Exclusive + Start = Tomorrow + End = the 15th two months on → New Territory.
   → Expected: `POST /v1/sa/territories` 2xx with partnerId, countries ["VN"], exclusivityType exclusive, exclusivityStartDate < exclusivityEndDate; toast "Territory assigned successfully".
4. The row and the cards show the assignment.
   → Expected: row PARTNER = the partner, COUNTRIES VN, EXCLUSIVITY Exclusive, DATE RANGE with both dates; Total Territories and Exclusive each +1.
5. Stored as sent.
   → Expected: `GET /v1/sa/territories?partnerId=` returns the label with exclusive, ["VN"] and the same start / end dates.
6. The partner's detail lists the territory.
   → Expected: "Territory Assignments" shows "EXCLUSIVE · <LABEL>" (the card loads after the page — polled).
7. Remove territory on the row.
   → Expected: DELETE 2xx; the row is gone; Total Territories back to its value in step 1.
**Teardown:** any territory of the partner is deleted (API); the partner is soft-deleted.
**Expected (overall):** an exclusive territory with effective dates can be assigned, seen and removed.
**Note:** PASS 2026-11-03 (TC 12060512). The Territory page is now deployed (it answered "Invalid id: 'territory'" until 2026-10-23). Not asserted: whether a second EXCLUSIVE territory on the same country is refused — PRD §5.4 defines exclusivity for deal routing only. Observed: after a refused empty submit, "Required" stays under Partner even once a partner is picked — **BUG-UI-052**. The pickers are Radix popovers: right after another popover closes, the first click on the next trigger only dismisses it — the page object waits for popovers to unmount and retries once; Exclusivity is opened from the keyboard.
#### PARTNER_UI_SA_PARTNER_MODULE_013 — PASSED
**Test Description:** The SA-side Partner Detail page (stgsa `/partners/<id>`) loads with its detail chrome — the Overview / Deals / Commission / Members tabs, the Tier & Performance + Territory Assignments sections, the partner info (id + type + tier), and the Partner-actions control.
**Setup (precondition):** Log in as super-admin (stgsa); self-seed a throwaway partner via **Onboard Partner** (the Directory list is unreliable on staging), pin its approval chain via API to 1 approver = the QA approver (added 2026-10-22: the global Partner setting was 0, so a UI-onboarded partner came up with the chain OFF and the creator saw the ⋮), then open its detail.
**Test Steps:**
1. The detail tabs render.
   → Expected: **Overview**, **Deals**, **Commission**, **Members** tabs are visible (Radix `role="tab"`). **(PASSES.)**
2. The Overview sections + partner info render.
   → Expected: **Tier & Performance** + **Territory Assignments** sections + partner company name + **Channel** type + **PAR-…** id are visible. **(PASSES.)**
3. The header as a Pending partner shows it to an SA who is not its assigned approver.
   → Expected: the **Approval chain** panel reads **"0 / N approved"** (N ≥ 1), and the **Partner actions** kebab (⋮) is **not** shown. **(PASSES.)**
**Expected (overall):** The SA Partner Detail loads with tabs, sections, partner info, and — for a Pending partner — the approval chain instead of the actions menu.
**Note:** PASSED — re-verified 2026-10-15 (TC 12060513). Step 3 changed with the approval-chain redesign: the ⋮ **Partner actions** menu is gated — on an **Active** partner it shows to Super Admin users, on a **Pending** partner only to the SA assigned as approver. The test logs in as the creating admin, which the chain never allows as approver, so a Pending partner shows the Approval-chain panel and no ⋮. Until 2026-10-14 step 3 expected the ⋮ (the old "⋮ → Approve" flow) and failed. Previously verified 2026-07-31. Read-only load check (empty-safe). Negative counterpart: N/A — read-only load. Idempotency: N/A. **Cleanup:** registered — the throwaway partner is deleted via the SA API at teardown — but currently **ineffective**: `DELETE /v1/sa/partners/{id}` only soft-deletes (**BUG-API-022**), so every run still leaves the partner on staging (reported in the run log as `CLEANUP LEAK`).
#### PARTNER_UI_SA_PARTNER_MODULE_014
**Test Description:** From the SA Partner Detail → **Members** tab, an SA invites a portal user (member) to an active partner; the new user appears in the Portal Users list with **Pending** status until it activates from the emailed link.
**Setup (precondition):** Log in as super-admin (stgsa); seed a throwaway partner already **Active** through the API — created by the admin, approved by the QA approver (ADMIN2) — then open it in the Directory (Status = Active) and go to the Members tab.
**Test Steps:**
1. The Members tab shows the Portal Users list (empty).
   → Expected: **Portal Users** heading + an **Add User** / **Add First User** control; empty-state "No portal users yet". **(PASSES.)**
2. Invite a portal user (First / Last / Email / Role via **Invite Portal User** → **Send Invitation**; no password — the user sets it from the emailed one-time link).
   → Expected: toast **"Invitation sent to <email>. The link expires in 3 days."**
3. The new user appears as a Pending row.
   → Expected: the new user's row shows the email + **Viewer** role + **Pending** status ("Invited … · Expires in 3 days", Resend / Cancel invitation); the header reads **Portal Users (1)**.
**Expected (overall):** An SA can add a portal user to a partner; it appears Active in the Portal Users list.
**Note:** PASS 2026-11-30 (TC 12060514, run_20261130_173730). Updated 2026-11-02 for the KYB/KYC invite flow: the form is "Invite Portal User" (no password) and the new user is Pending until it activates from the mail; not re-run yet (invites rate-limited, 429). Earlier: PASSED — re-verified 2026-10-15 (TC 12060514). The setup used to Approve the partner in the UI (⋮ → Approve); since the approval-chain redesign that is shown only to the partner's assigned approver and the creating admin never can be one, so the setup timed out (BUG-UI-013, closed 2026-10-15 as not a bug). Approval is a precondition here, so it now goes through the API QA approver. Previously verified 2026-08-03. Password for the throwaway staging user is generated and never logged. **Scope:** the Members tab exposes only **Add User** (create) + a per-row **Reset Password** action — there is **NO member deactivate / reactivate / suspend / remove** control on this build (verified live 2026-08-03: full row HTML + hover + keyword scan), so the deactivate/reactivate half of the original _014 intent is **not automatable** (UI not implemented). If/when that control ships, extend this TC. Negative counterpart: N/A — happy-path add (form-validation negatives are a separate TC). Idempotency: N/A — each add creates a distinct user (unique email). **Cleanup:** registered — the throwaway partner is deleted via the SA API at teardown — but currently **ineffective**: `DELETE /v1/sa/partners/{id}` only soft-deletes (**BUG-API-022**), so every run still leaves the partner on staging (reported in the run log as `CLEANUP LEAK`).
#### PARTNER_UI_SA_PARTNER_MODULE_015 — PASSED
**Test Description:** From the SA Partner Detail page, an Active partner is suspended via **Partner actions → Deactivate**. Expected: the partner transitions out of Active (Suspended/Inactive) and portal access is revoked.
**Setup (precondition):** Log in as super-admin (stgsa); seed a throwaway partner already **Active** through the API — created by the admin, approved by the QA approver (ADMIN2) — then open it in the Directory (Status = Active). It must read Active.
**Test Steps:**
1. Deactivate (suspend) the active partner — Partner actions → Deactivate → fill the required **Reason** in the "Deactivate Partner" dialog → confirm.
   → Expected: the request succeeds (dialog closes, no "Failed to deactivate partner" banner).
2. The partner is suspended and no error is shown.
   → Expected: no error banner; the status badge changes to Suspended/Inactive (polled — the badge refetches a few seconds after the action).
**Expected (overall):** An SA can suspend an Active partner from the UI; the partner loses portal access.
**Note:** PASSED — re-verified 2026-10-15 (TC 12060515). The setup's UI Approve (⋮ → Approve on a Pending partner) no longer exists for the creating admin since the approval-chain redesign (BUG-UI-013, closed 2026-10-15 as not a bug); the partner is now approved through the API QA approver. On the Active partner the ⋮ shows to Super Admin users, so Deactivate is still exercised in the UI. Previously verified 2026-09-30. **BUG-UI-008 fixed by FE:** the Deactivate dialog now has a required Reason textarea (Deactivate stays disabled until filled) and the request succeeds. Also updated 2026-09-30: the Directory now defaults to **Status = Active**, so the just-onboarded (Pending) partner is found by switching the Status filter to Pending first. History: until 2026-07-31 the dialog had no reason field and the BE rejected the call ("reason should not be empty"). Unblocks _016 (reactivate). Negative counterpart: N/A (single state-transition action). Idempotency: N/A. **Cleanup:** registered (SA API delete at teardown) but still only a soft-delete (**BUG-API-022**, `CLEANUP LEAK` in the run log).
#### PARTNER_UI_SA_PARTNER_MODULE_016
**Test Description:** From the SA Partner Detail page, a **Suspended** partner is reactivated via **Partner actions → Reactivate** and is Active again.
**Setup (precondition):** A throwaway partner seeded Active (API, QA approver), then suspended through the API (deactivate with a reason — suspending through the UI is _015's subject); open its detail with the Directory filter on Suspended.
**Test Steps:**
1. Partner actions → Reactivate.
   → Expected: the action is offered; no error banner after confirming.
2. The partner is Active again.
   → Expected: status badge Active; API status `active`.
**Teardown:** the partner is deleted.
**Expected (overall):** an SA can bring a suspended partner back from the UI.
**Note:** PASSED 2026-11-04 (TC 12060516): Partner actions → Reactivate is offered on a Suspended partner and brings it back to Active (badge + API) — BUG-UI-033 no longer reproduces (closed 2026-11-04). FAILED 2026-10-23 (TC 12060516) on step 1: a Suspended partner's detail shows **no Partner actions (⋮) button at all**, so there is no Reactivate on the UI — **BUG-UI-033** (the sa-partners-api spec has `/deactivate` but no reactivate route). Re-scoped from BLOCKED (the Suspended precondition depended on BUG-UI-008, now closed).
#### PARTNER_UI_SA_PARTNER_MODULE_017
**Test Description:** The partner's ASSIGNED approver rejects a Pending application with a reason: the partner moves to Rejected, the reason is shown and stored, and nothing more can be done to it. The creating admin is never offered Reject.
**Setup (precondition):** A Pending throwaway partner (API) whose approval chain is pinned to the QA approver (ADMIN2); two stgsa browsers — the creating admin and ADMIN2 (BLOCKED when ADMIN2 is not configured).
**Test Steps:**
1. The creating admin opens the partner.
   → Expected: status Pending; no "Partner actions" menu.
2. The assigned approver opens the partner.
   → Expected: Partner actions = Approve Partner / Reject Partner.
3. Reject Partner → the confirm → Cancel.
   → Expected: the dialog names the partner and says one rejection ends the application; Cancel sends no reject request; status still Pending.
4. Reject Partner → a reason in "Review notes" → Reject.
   → Expected: `POST …/partners/:id/reject` 2xx with `reviewNotes` = the reason; toast "Partner rejected"; badge Rejected; banner "This application was rejected" with the reason.
5. The rejection is stored.
   → Expected: API `status` rejected, `rejectionReason` = the reason, `rejectedBy` = the approver.
6. Reopen the rejected partner as the approver.
   → Expected: no Partner actions — it can be neither approved nor rejected again.
**Teardown:** the partner is soft-deleted.
**Expected (overall):** only the assigned approver can reject, the decision is final and its reason is kept.
**Note:** PASS 2026-11-03 (TC 12060517). The Reject control did not exist until at least 2026-08-03 (the menu offered only "Approve Partner"). The reason is OPTIONAL in the UI ("Review notes (optional)…"): an empty reject sends `{}` and still rejects (probed 2026-11-03) — **BUG-UI-053**; not asserted, the plan's "with a reason" is the case tested.
#### PARTNER_UI_SA_PARTNER_MODULE_018
**Test Description:** SA re-sends a portal user's invitation from Partner Detail → Members ("Resend invitation"): the button is locked during a 60-second cooldown, a confirm warns that the previous link stops working, the resend is sent and the invitation is renewed.
**Setup (precondition):** A FRESH invitation on the shared Channel partner, sent through the portal API by its admin (`PARTNER_CHANNEL_*`; SA-side invites are rate-limited); super-admin on that partner's Members tab.
**Test Steps:**
1. Read the fresh invitation's row.
   → Expected: status Pending; "Resend in Ns" shown and DISABLED; "Cancel invitation" enabled.
2. Wait out the cooldown; Resend invitation → the confirm → Cancel.
   → Expected: "Resend invitation" becomes clickable within 90 s; the dialog says a new link is sent and the previous one stops working; Cancel sends no resend request.
3. Resend invitation → Resend.
   → Expected: `POST /v1/sa/partner-users/:id/resend-invitation` 2xx; toast "New invitation sent to <email>."; still Pending; the button is back to "Resend in Ns", disabled.
4. Read the user through the API.
   → Expected: `status` pending_activation; `invitationExpiresAt` later than the first invite's.
**Teardown:** the invitation is cancelled (`POST /v1/sa/partner-users/:id/cancel-invitation`).
**Expected (overall):** SA can renew an invitation, with an anti-spam cooldown and a clear warning.
**Note:** PASS 2026-11-04 (TC 12060518). The plan's case is an EXPIRED invite, which only exists 72 h after sending — by team decision (2026-11-04) every run invites a fresh user and re-sends that invitation instead; an expired row offers the same "Resend invitation" button (probed 2026-11-02). Resend is also capped at 5 per 24 h per invite (BE `decideResend`); one per run stays well inside it.
#### PARTNER_UI_SA_PARTNER_MODULE_019 — BLOCKED (candidate; application-review UI not deployed)
**Candidate TC** (not yet in the plan). **Design:** PN027 — Request additional information from applicant.
**Intent:** From the SA partner-application review, request more information from a Pending applicant → the application enters an "info requested" state and the applicant is prompted.
**Block reason:** No **Request info / Additional information / More info** control exists on this build (verified live 2026-08-03). As with _017, a Pending partner's actions menu offers only "Approve Partner" and the whole-page keyword scan finds no request-info wording. Part of the same undeployed application-review FSM UI. Unblock when the review UI (with Request-info) ships.
#### PARTNER_UI_SA_PARTNER_MODULE_020
**Test Description:** On SA Partner Detail → Members, each user's row offers the actions its state allows.
**Setup (precondition):** The shared channel partner's Members tab (read-only — it holds Active, Suspended and invited users).
**Test Steps:**
1. Read the first Active user's row.
   → Expected: buttons Reset Password / Unlock / Disable.
2. Read the first Suspended user's row.
   → Expected: button Enable only.
3. Read the first invitation's row (status Pending or Invite expired).
   → Expected: buttons Resend invitation ("Resend in Ns" during its cooldown) / Cancel invitation.
**Teardown:** none.
**Expected (overall):** a disabled account can only be re-enabled; an invitation can only be resent or cancelled.
**Note:** PASS 2026-11-02 (TC 12060520) — moved to the shared partner: since the KYB/KYC invite flow a fresh member stays Pending until it activates from the emailed link, and a Pending user cannot be disabled (409), so a throwaway partner can no longer be seeded with an Active + a Suspended member. Step 3 added. Earlier: PASS 2026-10-28.

#### PARTNER_UI_SA_PARTNER_MODULE_021
**Test Description:** SA disables a portal user (reason required) and re-enables it (reason optional); the user's access and the partner's own Team page follow.
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password) — it signs in; SA opens that partner's Members tab. Two browsers (SA + portal admin).
**Test Steps:**
1. Disable, leave the reason empty.
   → Expected: the "Disable" confirm stays disabled.
2. Type a reason, confirm; the user signs in.
   → Expected: SA status Suspended; sign-in refused (4xx).
3. The portal admin's Team page, searched for the user.
   → Expected: DEACTIVATED (the portal's word for the same state — accepted as-is).
4. Enable with no reason, confirm; the user signs in.
   → Expected: "Enable" is clickable without a reason; SA status Active; sign-in 200.
**Teardown:** none (the member is re-enabled by the TC).
**Expected (overall):** an SA disable/enable takes effect at once on both sides.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-28.

#### PARTNER_UI_SA_PARTNER_MODULE_022
**Test Description:** SA unlocks a portal user locked out by wrong passwords.
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password) — it signs in; SA on the Channel partner's Members tab.
**Test Steps:**
1. Wrong passwords until the login answers "too many failed…" (threshold measured, ≤ 8 — OQ-28); then the right password.
   → Expected: locked; the right password is refused too.
2. SA clicks Unlock on the user's row (runs at once, no confirm — accepted as-is).
   → Expected: the row still reads Active.
3. The right password.
   → Expected: 200.
**Teardown:** none (the next TC using the member resets it).
**Expected (overall):** Unlock clears a lockout immediately — proven by the effect, since Unlock on an unlocked user also succeeds.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-28. The click returns before the unlock request lands — a login fired 80 ms after it still met the lockout — so the page object waits for the `/unlock` response before the test signs in.

#### PARTNER_UI_SA_PARTNER_MODULE_023
**Test Description:** SA "Invite Portal User" refuses bad input with a visible reason, and keeps the chosen role.
**Setup (precondition):** A throwaway Active partner with 1 invited (pending) user (API); SA on its Members tab.
**Test Steps:**
1. Send Invitation with every field empty.
   → Expected: Inline "Required" on the fields; no request sent.
2. Malformed email.
   → Expected: 400 on ONE click; "email must be an email" shown (inline in the form since 2026-11-04, a toast before).
3. An email that is already a user.
   → Expected: 409; the reason "This email can't be invited." is shown (since 2026-11-04 it no longer says the user exists).
4. Valid user with Role = Finance.
   → Expected: Listed as Finance, status Pending.
**Teardown:** The partner is deleted (soft delete).
**Expected (overall):** SA always says why a user was not invited.
**Note:** FAILED 2026-11-30 (TC 12060523, run_20261130_173730) on step 2 only — BUG-UI-049 (still open): after the empty submit, the first Send Invitation click sends nothing; steps 1, 3, 4 pass. FAILED 2026-11-04 (TC 12060523, run_20261104_150305) at step 2 only — **BUG-UI-049** (Open, logged 2026-11-04): after the empty submit of step 1, the FIRST Send Invitation click on the filled form clears the "Required" hints and sends nothing — no request, no message; a second click sends it (probed 2026-11-04 with a valid email too: 1st click no request, 2nd click 201). Without the empty submit first, one click sends (400 + inline reason). Steps 3–4 pass. Rewritten 2026-11-02 for the KYB/KYC invite flow (dev): the form lost its password field (the user sets it from the emailed link), so the "password under 8 characters" case and the "signs in" check are gone — a fresh member's first login is a manual test. Earlier: PASS 2026-10-29. Escape does not close the form — the TC reloads before the valid case. Not re-run yet: staging rate-limits invites (429 invite_rate_limited, 2026-11-02).

#### PARTNER_UI_SA_PARTNER_MODULE_024
**Test Description:** SA resets a portal user's password from the Members tab.
**Setup (precondition):** The Channel partner's fixed Viewer test member (`test_members.channel`, config/blazeup/config.yaml), reset by SA first (enable → unlock → new temp password) — it signs in; SA on the Channel partner's Members tab.
**Test Steps:**
1. Reset Password (runs at once — no confirm, accepted as-is).
   → Expected: An inline panel shows the new password (differs from the old).
2. Sign in with the old password.
   → Expected: Refused (4xx).
3. Sign in with the new password.
   → Expected: 200.
**Teardown:** none (the next TC using the member resets it).
**Expected (overall):** An SA reset hands over a working new password.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASS 2026-10-29.

#### PARTNER_UI_SA_PARTNER_MODULE_025
**Test Description:** On stgsa → Partners → Territory → "New Territory", an assignment whose End Date is before its Start Date is refused and nothing is stored (PRD §5.4 + data model `effectiveFrom / effectiveTo`).
**Setup (precondition):** An Active throwaway partner (API, QA approver); its territories are removed afterwards.
**Test Steps:**
1. Fill the form: the partner, a unique label, Andorra, Start = the 15th two months on, End = Tomorrow.
   → Expected: the form accepts the input.
2. Click New Territory.
   → Expected: refused — no request, or a 4xx with a message.
3. Read the partner's territories (API).
   → Expected: none with the label.
**Expected (overall):** an inverted date range cannot be saved.
**Note:** FAILED 2026-11-04 (TC 12060525, **BUG-UI-050**, run_20261104_144743): the calendar disables no day before the start, the form POSTs `exclusivityStartDate` 2026-12-15 / `exclusivityEndDate` 2026-11-05 and the BE answers 201 — the API twin is PARTNER_API_TERRITORIES_017. Negative TC by nature; idempotency N/A.
#### PARTNER_UI_SA_PARTNER_MODULE_026
**Test Description:** A country held EXCLUSIVELY by partner A cannot be assigned exclusively to partner B from the Territory page: the conflict is shown, the dialog stays open, nothing is stored (PRD §5.4 "Exclusive").
**Setup (precondition):** Two Active throwaway partners; A holds a free rule country (San Marino / Andorra / Monaco …, the first nobody holds exclusively) exclusively through the API.
**Test Steps:**
1. New Territory → partner B, a unique label, the same country, Exclusive → New Territory.
   → Expected: `POST /v1/sa/territories` 400.
2. Read the screen.
   → Expected: a toast with the exclusive-territory conflict message; the Assign Territory dialog is still open.
3. Read partner B's territories (API).
   → Expected: none.
**Expected (overall):** the UI refuses an exclusive overlap and says why.
**Note:** PASSED 2026-11-04 (TC 12060526, run_20261104_144743): toasts "Failed to assign territory" + "Request failed — Exclusive territory conflict: countries already exclusively assigned to another partner". API twin: PARTNER_API_TERRITORIES_012.
#### PARTNER_UI_SA_PARTNER_MODULE_027
**Test Description:** The Territory page's Partner / Country / Exclusivity filters narrow the list to matching rows and send their parameter.
**Setup (precondition):** Two Active throwaway partners: A holds country X exclusively, B holds country Y as preferred (API, distinct labels).
**Test Steps:**
1. Fresh page → Exclusivity = Exclusive.
   → Expected: the list request carries `exclusivityType=exclusive`; every row reads Exclusive; A's label listed, B's not.
2. Fresh page → Partner = A.
   → Expected: `partnerId=<A>`; every row's PARTNER is A; A's label listed, B's not.
3. Fresh page → Country = Y.
   → Expected: `country=<Y>`; every row's COUNTRIES contains Y; B's label listed, A's not.
**Expected (overall):** each filter returns only matching territories.
**Note:** PASSED 2026-11-04 (TC 12060527). Each filter is a popover of `[role=option]` rows; filters are not kept in the URL, so each step reloads the page. Read-only list: negative / idempotency N/A.
#### PARTNER_UI_SA_PARTNER_MODULE_028
**Test Description:** Assigning and removing a territory appear in the SA Audit Log (category Partner), naming the territory and the SA who acted (PRD §12 "Territory assignment changes").
**Setup (precondition):** An Active throwaway partner; a territory assigned then removed through the API by the SA UI user.
**Test Steps:**
1. Audit Log → category Partner; poll (≤ 2 min — the log is written asynchronously).
   → Expected: ≥ 1 row naming the territory label.
2. Read the rows.
   → Expected: a `partner.territory.assigned` and a `partner.territory.removed` row.
3. Read each row's actor.
   → Expected: the SA's name — not "Unknown user".
**Expected (overall):** territory changes are traceable to who made them.
**Note:** FAILED 2026-11-26 (run_20261126_173837) already at step 1 — no audit row names the new territory after 140 s, the same missing-Partner-events defect as **BUG-UI-031** (listed there as ALSO FAILS); BUG-UI-051 (step 3) cannot be re-checked until it is fixed. Earlier: FAILED 2026-11-04 (TC 12060528, **BUG-UI-051**): both rows are listed, but the actor reads **"Unknown user 6aa3…5283"** (partner-account rows of the same minute read "Trang Le"). The API rows carry the actor (`actor.userId`) — PARTNER_API_TERRITORIES_010 passes. Partner events reach the Audit Log again (BUG-UI-031 symptom not seen on this run).

#### PARTNER_UI_SA_PARTNER_MODULE_029
**Test Description:** On the SA commission ledger the SA approves an ACCRUED commission in its drawer, then marks it paid with a payment reference → Paid; the ledger and the drawer show the commission's amount and name the approver.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal`: an EXISTING won Referral deal of the fixed Referral partner (rules as API _025; none → BLOCKED). The commission is accrued for THIS run through the API (one simulated 1,200 USD payment on that deal; rate 12 % → net $144); its approval chain is pinned to the SA UI user (`sa_user_id`) — a commission has no human creator, so this is no self-approval. SA logged in on stgsa. The ledger (`/partners/commissions`) lists the newest commission first and has no commission-id column, so setup asserts through the API that the newest commission is this TC's own, and every outcome is read back by id.
**Test Steps:**
1. The ledger's first row is the commission: Accrued, its amounts.
   → Expected: STATUS Accrued; GROSS and NET PAYOUT = the commission's amounts in whole units ($144).
2. Its drawer offers Reject and Approve Commission only.
   → Expected: drawer Status Accrued; actions = Reject, Approve Commission.
3. Approve Commission → Approved, the approver named.
   → Expected: drawer Status Approved; API `status=approved`; "Approved By" shows the approver's name, not a raw user id.
4. Mark as Paid with a payment reference → Paid.
   → Expected: drawer Status Paid; API `status=paid`, `paymentRef` = the reference; the drawer's Payment Ref shows it.
5. A paid commission offers Clawback only.
   → Expected: actions = Clawback.
**Teardown:** none — the PAID commission stays on the shared deal.
**Expected (overall):** the SA can approve and pay a commission from its drawer, and the ledger shows the right amount and approver.
**Note:** 2026-11-26 (run_20261126_173837): step 1 PASSES — BUG-UI-054 CLOSED 2026-11-27; still FAILS on step 3 (BUG-UI-055). Earlier: FAILED 2026-11-06 (TC 12060529, run_20261106_150409) on steps 1 and 3 only (both soft-collected — the flow itself works): GROSS / NET PAYOUT read **$1.44** for a $144 commission (the ledger divides the whole-unit amount by 100 — **BUG-UI-054**), and "Approved By" reads the raw user id `6aa38ceace02b83220d35283` (**BUG-UI-055**). The partner portal shows the same commission correctly ($144 USD, approver named).

#### PARTNER_UI_SA_PARTNER_MODULE_030
**Test Description:** The SA claws back a PAID commission from its drawer (Clawback → Initiate Clawback: reason required, amount blank = the whole net) → Clawback; no action is left.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal`: an EXISTING won Referral deal of the fixed Referral partner (rules as API _025; none → BLOCKED). The commission is accrued for THIS run through the API (one simulated 1,200 USD payment on that deal; rate 12 % → net $144), then approved (QA approver) and marked paid through the API. SA logged in on stgsa. The ledger (`/partners/commissions`) lists the newest commission first and has no commission-id column, so setup asserts through the API that the newest commission is this TC's own, and every outcome is read back by id.
**Test Steps:**
1. The first row is the commission, Paid, offering Clawback.
   → Expected: STATUS Paid; drawer actions = Clawback.
2. Clawback opens 'Initiate Clawback', locked without a reason.
   → Expected: the dialog opens; Initiate Clawback disabled with an empty reason.
3. A reason, amount left blank → Clawback of the whole net amount.
   → Expected: drawer Status Clawback; API `status=clawback`, `clawbackAmountCents` = the net amount (whole units), `clawbackReason` = the reason.
4. A clawed-back commission offers no action.
   → Expected: no action button.
**Teardown:** none — the CLAWBACK commission stays on the shared deal.
**Expected (overall):** the SA can claw back a paid commission from the UI, with a reason.
**Note:** PASSED 2026-11-06 (TC 12060530, run_20261106_150409). The Initiate Clawback / Reject boxes are matched by CSS: opened over the drawer they are hidden from the accessibility tree, so role queries find nothing inside them. The partial-amount field ("Clawback amount in $") is not exercised.

#### PARTNER_UI_SA_PARTNER_MODULE_031
**Test Description:** The SA rejects an ACCRUED commission from its drawer (Reject → Reject Commission: reason required) → Disputed (the BE has no "rejected" status); no action is left.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal`: an EXISTING won Referral deal of the fixed Referral partner (rules as API _025; none → BLOCKED). The commission is accrued for THIS run through the API (one simulated 1,200 USD payment on that deal; rate 12 % → net $144); its approval chain is pinned to the SA UI user (`sa_user_id`). SA logged in on stgsa. The ledger (`/partners/commissions`) lists the newest commission first and has no commission-id column, so setup asserts through the API that the newest commission is this TC's own, and every outcome is read back by id.
**Test Steps:**
1. The first row is the commission, Accrued, offering Reject.
   → Expected: STATUS Accrued; drawer actions include Reject.
2. Reject opens 'Reject Commission', locked without a reason.
   → Expected: the dialog opens; Reject Commission disabled with an empty reason.
3. A reason, then Reject Commission → Disputed.
   → Expected: drawer Status Disputed; API `status=disputed`, `disputeReason` = the reason; the drawer's Dispute Reason shows it.
4. A disputed commission offers no action.
   → Expected: no action button.
**Teardown:** none — the DISPUTED commission stays on the shared deal.
**Expected (overall):** the SA can reject a commission from the UI, with a reason, and it ends Disputed.
**Note:** PASSED 2026-11-06 (TC 12060531, run_20261106_150409). The SA UI has no "Dispute" action (only Reject on an Accrued row), although the API lets the SA dispute an Approved commission (API _026).

#### PARTNER_UI_SA_PARTNER_MODULE_032
**Test Description:** Row ⋮ → Extend protection: the dialog stays locked until days + reasoning are given, refuses more than 180 days, and a valid extension pushes the deal's protection expiry out by exactly the days added.
**Setup (precondition):** SA UI user logged in on stgsa (`/partners/deals`). The deals are built on a throwaway partner (deleted at teardown) and REGISTERED BY THE QA APPROVER (ADMIN2) through the API, so the SA UI user is never the registrant — BE rules (probed 2026-11-06): the registrant may neither approve, nor be or assign the mark-won approver. One APPROVED deal (chain = the SA UI user, approved by it through the API), so protection is running; its `protectionExpiresAt` is recorded.
**Test Steps:**
1. ⋮ Extend protection opens its dialog, locked while empty.
   → Expected: the ⋮ menu offers Extend protection; the "Extend Protection" dialog opens; its Extend Protection button is disabled.
2. More than 180 days is refused; nothing changes.
   → Expected: 181 days + a reason → the button stays disabled (if it were enabled and clicked, the BE must refuse); `protectionExpiresAt` unchanged.
3. 30 days with a reason → the expiry moves out by 30 days.
   → Expected: the dialog closes; `protectionExpiresAt` = before + 30 days.
**Teardown:** throwaway partner deleted.
**Expected (overall):** the SA can extend a deal's protection within 1–180 days, with a reason.
**Note:** PASSED 2026-11-06 (TC 12060532, run_20261106_172959). Step 2 soft-collects. The dialog stacks on the page and is addressed by CSS + its copy ("Add days to this deal…"), not by ARIA role.

#### PARTNER_UI_SA_PARTNER_MODULE_033
**Test Description:** On an approved deal with nobody to mark it won/lost, the SA opens Assign approver, the picker does not offer the deal's registrant, and the SA assigns itself → Mark as Lost / Mark as Won unlock.
**Setup (precondition):** SA UI user logged in on stgsa (`/partners/deals`). The deals are built on a throwaway partner (deleted at teardown) and REGISTERED BY THE QA APPROVER (ADMIN2) through the API, so the SA UI user is never the registrant — BE rules (probed 2026-11-06): the registrant may neither approve, nor be or assign the mark-won approver. One APPROVED deal with no `markWonApproverId`.
**Test Steps:**
1. Needs a mark-won approver: Mark as Lost / Won are locked.
   → Expected: the drawer says "Needs mark-won approver"; Mark as Lost and Mark as Won disabled.
2. Assign approver: the picker does not offer the deal's registrant.
   → Expected: the "Assign mark-won approver" dialog ("The person who registered the deal cannot be picked") → slot 1's options exclude ADMIN2's email.
3. Pick the SA UI user, Assign → it is the mark-won approver.
   → Expected: the dialog closes; API `markWonApproverId` = the SA UI user.
4. Mark as Lost / Mark as Won are unlocked for it.
   → Expected: both enabled.
**Teardown:** throwaway partner deleted.
**Expected (overall):** a deal gets exactly one mark-won approver, never its registrant, and only that SA can close it.
**Note:** PASSED 2026-11-06 (TC 12060533, run_20261106_172959). Step 2 soft-collects.

#### PARTNER_UI_SA_PARTNER_MODULE_034
**Test Description:** The assigned mark-won approver marks an approved deal lost from the drawer → LOST; a lost deal offers neither Mark as Won nor Mark as Lost.
**Setup (precondition):** SA UI user logged in on stgsa (`/partners/deals`). The deals are built on a throwaway partner (deleted at teardown) and REGISTERED BY THE QA APPROVER (ADMIN2) through the API, so the SA UI user is never the registrant — BE rules (probed 2026-11-06): the registrant may neither approve, nor be or assign the mark-won approver. One APPROVED deal; its mark-won approver = the SA UI user (API).
**Test Steps:**
1. The drawer offers Mark as Lost, enabled.
   → Expected: Mark as Lost enabled.
2. Mark as Lost → the deal is LOST.
   → Expected: the row reads LOST; API `status=lost`.
3. A lost deal offers neither Mark as Won nor Mark as Lost.
   → Expected: neither button in the drawer.
**Teardown:** throwaway partner deleted.
**Expected (overall):** the mark-won approver can close a deal as lost, once.
**Note:** PASSED 2026-11-06 (TC 12060534, run_20261106_172959). Mark as Lost acts at once — no confirmation and no reason asked (probed 2026-11-06); not asserted either way.

#### PARTNER_UI_SA_PARTNER_MODULE_035
**Test Description:** The assigned approver rejects a registered deal with a review note → REJECTED; an SA user who is not on a deal's chain is offered neither Reject nor Approve Deal.
**Setup (precondition):** SA UI user logged in on stgsa (`/partners/deals`). The deals are built on a throwaway partner (deleted at teardown) and REGISTERED BY THE QA APPROVER (ADMIN2) through the API, so the SA UI user is never the registrant — BE rules (probed 2026-11-06): the registrant may neither approve, nor be or assign the mark-won approver. Two REGISTERED deals: chain = the SA UI user / chain = another SA user (ADMIN3, `second_approver_user_id`; none → BLOCKED).
**Test Steps:**
1. Off the chain: no Reject, no Approve Deal.
   → Expected: the other SA's deal drawer has neither button.
2. The approver writes a review note and rejects → REJECTED.
   → Expected: the row reads REJECTED; API `status=rejected`; the note is stored.
3. A rejected deal offers neither Reject nor Approve Deal.
   → Expected: neither button in the drawer.
**Teardown:** the deal still registered is rejected by ADMIN2; throwaway partners deleted.
**Expected (overall):** only an approver on the chain can reject a deal, and the rejection is final.
**Note:** PASSED 2026-11-06 (TC 12060535, run_20261106_172959). Reject acts at once (no confirmation).

#### PARTNER_UI_SA_PARTNER_MODULE_036
**Test Description:** Approval Settings (`/partners/approval-settings`) shows the API's approval-chain defaults; changing the Commission payouts default approver enables Discard / Save; Discard puts it back, Save stores it; a required count higher than the approvers chosen cannot be saved.
**Setup (precondition):** SA UI user logged in on stgsa. The settings are GLOBAL: snapshot them through `GET /v1/sa/approval-settings` first. Only the Commission payouts rule is touched; the required count is never set to 0. The new default approver is the QA approver (ADMIN2), or the SA UI user when ADMIN2 already holds the slot.
**Test Steps:**
1. Open the page.
   → Expected: each section's "required approvers" equals the API; Commission payouts shows as many approver slots as its count; Save and Discard disabled.
2. Change the Commission payouts approver #1, then Discard.
   → Expected: Save / Discard enable on the change; after Discard the slots read as before and the API rule is unchanged.
3. Change it again and Save.
   → Expected: API `commission.defaultApprovers` = [the new approver]; the partner rule untouched; Save disabled again.
4. Set required approvers to 2 with one approver chosen.
   → Expected: Save stays disabled (if the form lets it through, the API rule must still be unchanged).
**Teardown:** the snapshot is PUT back (finally).
**Expected (overall):** the page reflects the stored rules, unsaved edits can be discarded, a save is stored, an incomplete chain cannot be saved.
**Note:** PASSED 2026-11-06 (TC 12060536, run_20261106_203604).

#### PARTNER_UI_SA_PARTNER_MODULE_037
**Test Description:** SA Deals (`/partners/deals`): the 4 summary cards and the 8 status tabs equal `GET /v1/sa/deals/stats`.
**Setup (precondition):** SA UI user logged in on stgsa. Read-only. The page is read first, then the API.
**Test Steps:**
1. Read the 4 summary cards.
   → Expected: Total Estimated ACV (Won) = `wonEstimatedAcvCents` (whole units, within the card's K/M rounding); Pending approval = `byStatus.registered`; Won = `wonCount`; Conflict detected = `conflictedCount`.
2. Read the 8 status tabs.
   → Expected: All = `total`; Pending / Approved / In Progress / Won / Expired / Lost / Rejected = `byStatus` registered / approved / in_progress / won / expired / lost / rejected.
**Teardown:** none — read-only.
**Expected (overall):** every number on the Deals page equals the stats API.
**Note:** PASSED 2026-11-06 (TC 12060537, run_20261106_221900).

#### PARTNER_UI_SA_PARTNER_MODULE_038
**Test Description:** SA Directory (`/partners`): Total Partners / Active / Pending Approval / Premier Tier equal the platform's partner counts (`GET /v1/sa/partner-analytics` → `partners`).
**Setup (precondition):** SA UI user logged in on stgsa. Read-only. The Directory opens filtered to Active and paged by 20 — a summary card must not depend on either.
**Test Steps:**
1. Read the 4 summary cards.
   → Expected: Total Partners = `partners.total`; Active = `byStatus.active`; Pending Approval = `byStatus.pending`; Premier Tier = `byTier.premier`.
**Teardown:** none — read-only.
**Expected (overall):** the cards count the whole platform, not the current page/filter.
**Note:** FAILED 2026-11-06 (TC 12060538, run_20261106_221900): Total Partners 87 vs 6460, Active 20 vs 87, Pending Approval 0 vs 83, Premier Tier 0 vs 12. The cards count the rows of the current filtered list (Active filter → 87 rows; first page → 20 Active) instead of the platform. Logged as BUG-UI-057 (2026-11-06).

#### PARTNER_UI_SA_PARTNER_MODULE_039
**Test Description:** SA Analytics (`/partners/analytics`, current year): every KPI card, the deal funnel and the tier distribution equal `GET /v1/sa/partner-analytics` for the same year.
**Setup (precondition):** SA UI user logged in on stgsa. Read-only. Money in whole USD (ADR 029: `…Cents` fields hold whole units since 2026-10-26).
**Test Steps:**
1. KPI cards.
   → Expected: Total Partners = `partners.total`; "N active" = `activeCount`; Total ARR (Programme) = `tierArr.totalCents`; Pending Payouts = USD `pendingCents`; Clawback Exposure = USD `clawbackExposureCents`; Win Rate = `funnel.winRate` × 100 %. Avg Deal Size is logged, not asserted (one average per currency; the page's combining rule is not specified).
2. Deal funnel.
   → Expected: Registered / Approved / Closed / Won = `deals.funnel`.
3. Tier distribution.
   → Expected: Registered / Select / Advanced / Premier = `partners.byTier`.
**Teardown:** none — read-only.
**Expected (overall):** every Analytics number equals the API.
**Note:** FAILED 2026-11-06 (TC 12060539, run_20261106_221900): steps 2–3 pass; step 1 — Total ARR $20.52M vs 2,052,469,977, Pending Payouts $23.52 vs 2,352, Clawback Exposure $19.2 vs 1,920: the 3 money cards are divided by 100 (pre-ADR-029 cents handling); Avg Deal Size is not divided (inconsistent). Logged as BUG-UI-058 (2026-11-06); same cause as BUG-UI-054.

### UI · SECURITY_COMPLIANCE

Cross-cutting security/compliance TCs — mostly SA-side / multi-partner / behavioural, so not directly buildable on the current partner-portal setup.

#### PARTNER_UI_SECURITY_COMPLIANCE_001
**Test Description:** Another partner's client is not visible in the portal. The portal opens a client by URL (`/clients/<tenant id>`), so the cross-partner vector is a guessed or shared link: another partner's tenant must answer exactly like a tenant that does not exist — no data, and no "exists but not yours" difference to probe with.
**Setup (precondition):** Shared partner with ≥ 1 client (UI); one tenant attributed to ANOTHER partner, read from the SA attribution ledger (`GET /v1/sa/partner-attributions?status=active`, the first `clientTenantId` not in the partner's own list).
**Test Steps:**
1. The partner's own client opens (control).
   → Expected: the client detail page.
2. Another partner's client by URL.
   → Expected: "This client was not found."; none of ARR at signing / Client information / Commission terms on the page.
3. A made-up id (`999999`).
   → Expected: the same page as step 2 (ids masked) — no existence oracle.
**Expected (overall):** a partner cannot see, or confirm the existence of, another partner's client.
**Note:** PASSED 2026-11-04 (TC 12060901): the partner's own tenant ids now come from the list request — the CLIENT column shows the company name since 2026-11-03, and that name in /clients/<id> answered "This client was not found." PASSED 2026-10-23 (TC 12060901, foreign tenant `000197`). Read-only. Negative by nature. API twin of the oracle check: PARTNER_API_CLIENT_HEALTH_MSP_017.


#### PARTNER_UI_SECURITY_COMPLIANCE_002
**Test Description:** A completed SA action on a partner is visible in the SA Audit Log (stgsa `/audit-log`) with its action and actor. File: `tests/blazeup/ui/partner_sa/test_sa_audit_log.py`.
**Setup (precondition):** A throwaway partner created by the SA UI user and approved by the QA approver (API — the subject is the log, not the actions); deleted at teardown.
**Test Steps:**
1. Audit Log → category "Partner" lists events for the partner.
   → Expected: ≥ 1 row naming the partner (polled ≤ 2 min — the log is written asynchronously).
2. The entry names the action and the actor.
   → Expected: a `partner.account.approved` row with actor "QA Automation".
**Expected (overall):** SA actions on partners are traceable in the audit log.
**Note:** FAILED again 2026-11-27 (run_20261127_101659) on step 1 — **BUG-UI-031 REOPENED**: the newest 'Partner' event is Nov 23, 05:55 PM; PASSED 2026-11-03. Earlier: FAILED 2026-10-23 (TC 12060902) on step 1: no row for the partner after 2 minutes — the newest "Partner" event on the page is from Oct 22, 08:18 PM (~21 h earlier), so partner events have not reached the SA Audit Log since — **BUG-UI-031**. The page itself works (auth events of the same minute are listed). Partner category events look like `partner.account.approved` · actor · resource label (seen on Oct 22). The sa-partners-api's own audit log is covered by PARTNER_API_AUDIT_LOG_*.


#### PARTNER_UI_SECURITY_COMPLIANCE_003
**Test Description:** The register wizard REQUIRES only the agreed prospect data. PRD risk R7 (PDPA/PDPL — partners in Vietnam/UAE) minimises prospect data at registration to "domain + name + email"; agreed scope (QA, 2026-10-27): Country is required too, every other prospect field must stay optional. Read-only — nothing is submitted.
**Setup (precondition):** Shared partner; open the wizard on step 1 (the prospect form).
**Test Steps:**
1. Company name, domain, country, contact name and email are asked as required.
   → Expected: each of Company name, Domain, Country, Full name, Email is shown with a required mark (`*` on its label).
2. Every other prospect field is optional.
   → Expected: Headcount, Logo URL, Phone and Title carry no required mark.
**Expected (overall):** the prospect form forces no more data than the agreed scope.
**Note:** PASS 2026-11-03 (TC 12060903, re-scoped scope). Re-scoped 2026-10-27: BUG-UI-032 (wizard asks beyond R7) closed as not a bug by QA — Country is needed to price the plan per country (base price + discount), for the conflict check and the tenant region; Headcount / Logo URL / Phone / Title are optional. Previously FAILED 2026-10-23 on the strict R7 reading (no field beyond domain + name + email).

- PARTNER_UI_SECURITY_COMPLIANCE_004 — BLOCKED (Compliance: SA impersonation → "pending legal decision" placeholder; the impersonation/legal-placeholder feature is not implemented on this build)

#### PARTNER_UI_SECURITY_COMPLIANCE_005
**Test Description:** Refused logins on the partner portal login form say why, and the right credentials still sign in. A wrong password and an unknown email show the same credentials message (no account enumeration), stay on `/login` without a reload and keep the typed email; empty fields are stopped by the browser. The UI twin of BUG-API-045 (2061009 / 2061405 assert the HTTP status): the BE is moving a refused login from 400 back to 401 (dev, 2026-10-29), and a frontend that treats every 401 as "session expired" would show the wrong screen — so the login's status code is LOGGED here, not asserted.
**Setup (precondition):** A signed-out portal browser on `/login`; the channel partner account (`PARTNER_CHANNEL_*`). Lockout safety: the account locks after 4 consecutive wrong passwords (PARTNER_API_PARTNER_USERS_015) — this TC types ONE wrong password on it and signs in right after.
**Test Steps:**
1. Right email + wrong password → Login.
   → Expected: a credentials message ("Invalid credentials") in the error box; still on `/login`; the page did not reload; the email is kept; no "session expired" text.
2. An unknown email + any password → Login.
   → Expected: exactly the same message as step 1; still on `/login`.
3. Empty email + password → Login.
   → Expected: no login request is sent; the browser marks the Email field as required.
4. The right email + password + the 2FA code.
   → Expected: the portal leaves `/login` and the Dashboard renders.
**Expected (overall):** a refused login is explained on the form, never read as an expired session, and does not stop the right credentials from working.
**Note:** PASSED 2026-10-29 (TC 12060905). Both refusals answered HTTP 400 "Invalid credentials" (BUG-API-045 still on staging) — logged, not asserted, so the TC stays valid once the 401 fix lands. The error box is `role="alert"`; empty fields are stopped by the browser's `required` check ("Please fill out this field.").
#### PARTNER_UI_SECURITY_COMPLIANCE_006
**Test Description:** A signed-out visitor opening any portal page by URL is sent to /login, and no portal data is served on the way.
**Setup (precondition):** A signed-out portal browser; every `…/partner/portal|directory/…` response is recorded.
**Test Steps:**
1. Each portal page opened by URL lands on /login.
   → Expected: /dashboard, /deals, /commissions, /clients, /team, /resources, /profile and a client detail (/clients/000417) all end on /login; the login form shows.
2. No portal data was served without a session.
   → Expected: no 2xx data response.
**Expected (overall):** nothing of the portal is reachable without signing in.
**Note:** PASSED 2026-10-30 (TC 12060906).
#### PARTNER_UI_SECURITY_COMPLIANCE_007
**Test Description:** "Forgot password?" validates the email and answers every address with the same neutral sentence, so the page cannot tell who has an account. Only a made-up address is submitted — a real one would reset that account's password.
**Setup (precondition):** A signed-out portal browser on /login.
**Test Steps:**
1. 'Forgot password?' opens the reset form.
   → Expected: "Reset your password" shows; the Login button is gone.
2. Empty email → Send is disabled.
   → Expected: "Send temporary password" disabled.
3. A malformed email → the browser stops it.
   → Expected: no reset request; the Email field explains the format.
4. An unknown email → 200 and the neutral sentence (no enumeration).
   → Expected: `POST …/partner/auth/forgot-password` 2xx; "If an account exists for that email, we've sent password-reset instructions."
5. 'Back to sign in' returns to the login form.
   → Expected: the Login button shows.
**Expected (overall):** the reset form validates its input and never reveals whether an account exists.
**Note:** PASSED 2026-10-30 (TC 12060907).
#### PARTNER_UI_SECURITY_COMPLIANCE_008
**Test Description:** The Profile "Change Password" form refuses an empty form, a confirmation that does not match and a wrong current password — each with a message — and a refused change (401) does not sign the user out (the FE must not read that 401 as an expired session). Never submits a change that could succeed: the account is the shared one.
**Setup (precondition):** The channel partner signed in, on /profile.
**Test Steps:**
1. Empty form → nothing is sent, the browser flags the first empty field.
   → Expected: no change-password request; the browser's own required-field tooltip on Current Password ("Please fill out this field.").
2. New ≠ Confirm → 'New passwords do not match', nothing sent.
   → Expected: no request; "New passwords do not match".
3. Wrong current password → refused with a message, still signed in.
   → Expected: the request is refused (4xx); a message says the current password is wrong; the user stays signed in.
**Expected (overall):** every refused change says why and keeps the session.
**Note:** PASSED 2026-10-30 (TC 12060908). Step 1: the inputs are `required`, so the BROWSER shows its own tooltip — not in the DOM; it is read from the field's `validationMessage` (a first version searched the page text, found nothing and reported a false "no feedback"). Step 2: "New passwords do not match". Step 3: a wrong current password → `POST …/change-password` 401 + "Current password is incorrect", still signed in. Step 3 sends ONE wrong current password per run on the shared account.
#### PARTNER_UI_SECURITY_COMPLIANCE_009
**Test Description:** A non-admin partner user turns two-factor authentication on and off from the Profile, and afterwards signs in without a code. Runs on the fixed Viewer (`PARTNER_VIEWER_*`), never on the shared admin: an admin cannot switch 2FA off (PRD / dev, 2026-11-01 — "Disable" there only re-enrols). The account starts and ENDS with 2FA off; the secret the test enrols is thrown away.
**Setup (precondition):** The Viewer signed in (no code asked); its Profile shows 2FA "Disabled" (BLOCKED otherwise, or when `PARTNER_VIEWER_*` is not configured).
**Test Steps:**
1. Set up 2FA (key + code) → Enabled.
   → Expected: "Set up" opens the panel (QR + manual key); the code from the key enrols (`POST …/mfa/totp/enroll` 2xx); the badge reads Enabled.
2. Disable right away → Disabled, and nothing left open.
   → Expected: the dialog asks only the current password; `POST …/mfa/disable` 2xx; badge Disabled; the setup panel is NOT re-opened and no new `…/mfa/setup` is requested.
3. Set up again, leave the page, come back, Disable → clean.
   → Expected: still Enabled after Dashboard → Profile; Disable → Disabled; no setup panel.
4. Sign out and in again → no code is asked.
   → Expected: the Viewer reaches the portal with email + password only.
**Expected (overall):** a non-admin controls their own 2FA, and turning it off leaves a clean state.
**Note:** FAILED 2026-11-02 (TC 12060909, **BUG-UI-045**) on step 2 only: right after enabling, Disable answers 204 and the badge says Disabled, but the page calls `…/mfa/setup` again and re-opens the setup panel with a NEW QR/key — the user has to press Cancel (first reported by QA from manual testing). Steps 3–4 PASS. Every full page load waits for the network to be quiet: reloading while the single-use session refresh is in flight signed the user out (same as SHELL_004 / SHELL_007).
#### PARTNER_UI_SECURITY_COMPLIANCE_010
**Test Description:** The login form's Show / Hide password button reveals and masks the typed password without changing it. Nothing is submitted.
**Setup (precondition):** A fresh, signed-out browser on /login.
**Test Steps:**
1. Type a password.
   → Expected: the input is `type=password` (masked), holds the typed value; a "Show password" button.
2. "Show password".
   → Expected: `type=text` (readable), same value; the button now reads "Hide password".
3. "Hide password".
   → Expected: `type=password` again, same value; the button reads "Show password".
**Expected (overall):** the user can check what they typed, and it is masked by default.
**Note:** PASS 2026-11-02 (TC 12060910).
### UI · TRAINING

**Whole module BLOCKED — not deployed on the partner portal** (re-verified live 2026-07-30, thorough probe: clean login + long wait). The partner nav has 6 items — Dashboard, Deals, Commissions, Directory, Resources, My Apps — with **no "Training"**; `/training`, `/certifications`, `/learning` do **not render** a `<main>`. The training / certification experience these TCs describe is not built/exposed (certification data exists SA-side — the SA partner-detail Members tab has a CERTIFICATE column — but there is no partner-facing Training page). Unblock when the Training module is deployed + certification fixture data exists.
- PARTNER_UI_TRAINING_001 — BLOCKED (view Training page: certifications + progress + locked/unlocked modules — module not deployed)
- PARTNER_UI_TRAINING_002 — BLOCKED (certification completed → status updates: module not deployed)
- PARTNER_UI_TRAINING_003 — BLOCKED (continue in-progress learning path → current module opens: module not deployed)

### UI · E2E_REFERRAL

End-to-end journeys of the **Referral** partner type across both apps, in journey order: _001 how a Referral partner account comes to exist (throwaway partner per run, deleted at the end); _002 a deal on the fixed Referral account (`PARTNER_REFERRAL_*`) from the portal wizard to a paid commission (deal, tenant and commission are kept on staging for a person to inspect). File: `tests/blazeup/e2e/partner/test_referral_ui.py`. Marked `e2e`: run only on request (`--execute <id>` / `--marker e2e`), never in `--module partner`. Split 2026-11-06 from E2E_DEAL_LIFECYCLE + E2E_PARTNER_ONBOARDING (one feature per partner type, numbered in journey order).

#### PARTNER_UI_E2E_REFERRAL_001
**Test Description:** A Referral partner from SA onboarding to its admin's first portal login with 2FA: the SA onboards it on the Directory with Partner Type = Referral, it is approved, the SA invites an Admin portal user on the Members tab (Pending, link mailed), and that user's first portal login lands on the forced 2FA setup, enrols with the shown key, then signs in again with password + code.
**Setup (precondition):** Two browsers — SA dashboard (SA UI user) and partner portal (starts signed out: the new user's credentials only exist mid-test). The QA approver (ADMIN2) must be available: the creating admin can never approve its own partner, so step 2 goes through the API QA approver.
**Test Steps:**
1. The SA opens Partners → Directory → **Onboard Partner**, fills Company Name + Business Email, picks **Partner Type = Referral** and submits.
   → Expected: the partner exists with `type` referral and `status` pending (API); its detail shows the **Pending** badge and the type **Referral**.
2. The QA approver approves the partner (API).
   → Expected: the detail's status badge reads **Active**.
3. On the **Members** tab the SA clicks **Add User**, fills First / Last Name, Email, picks **Role = Admin** and clicks **Send Invitation** (no password any more).
   → Expected: toast "Invitation sent to …"; the new user is listed with role admin, status Pending.
4. The new user signs in on the partner portal (email + password).
   → Expected: the forced setup screen **"Two-factor authentication required"** shows, with a QR code and the manual key.
5. Negative, then positive: the user types a wrong code (000000), then the current TOTP code computed from the shown key.
   → Expected: the wrong code shows **"Invalid TOTP code"** and the screen stays; the right code closes the screen and the dashboard loads.
6. In a new browser session the user signs in with password + the current TOTP code (from a new 30 s window — a code is accepted only once).
   → Expected: the dashboard loads; no setup screen.
7. The dashboard belongs to the new partner.
   → Expected: the Tier & Performance panel reads **Registered**; **Active clients** = 0.
**Teardown:** the partner is deleted (soft delete, BUG-API-021).
**Expected (overall):** an SA can onboard a Referral partner and give it an admin who can secure the account with 2FA and sign in.
**Note:** Since 2026-11-02 (KYB/KYC invite flow, dev) steps 4–7 are BLOCKED: the new user activates from the emailed link (token in the mailbox only) — manual test; steps 1–3 run. Earlier: PASS 2026-10-26 (first run). Probed the same day: on the Onboard and Add User forms a mouse click does not open the Partner Type / Role comboboxes, keyboard (focus + Enter) does — the page object picks options that way; the 2FA screen submits by itself on the 6th digit, and its key is generated per page load. Who must enrol 2FA (role- vs tier-based) is still open (PRD §9.1 vs architecture §14.8, OQ-14); this TC follows what the portal does today: an **admin** is forced to set it up. API twin: PARTNER_API_E2E_REFERRAL_001. Renamed 2026-11-06 (E2E split by partner type): was PARTNER_UI_E2E_PARTNER_ONBOARDING_003, TC 12060703 — now TC 12060701. Run 2026-11-07 (run_20261107_223628): steps 1–3 PASS, BLOCKED at step 4 as expected (emailed activation).

#### PARTNER_UI_E2E_REFERRAL_002
**Test Description:** Referral journey through both apps on the fixed Referral partner (`PARTNER_REFERRAL_*` — its wizard fixes the deal type to Referral, billing direct, requirement 2.2): the partner registers a deal in the portal wizard; the SA approves it and marks it Won in the SA Partners / Deals drawer; the run waits while provisioning goes `awaited` → `resolved`; the portal shows the deal Won, the tenant under My Clients and the new client on the dashboard; a client payment accrues a commission the portal lists as ACCRUED; the SA approves it and marks it paid in the SA Partners / Commission drawer; the portal shows it PAID.
**Setup (precondition):** Two browsers — partner portal (the Referral account + its TOTP) and SA dashboard (SA UI user). `SA_INTERNAL_API_KEY` set (the client payment comes from the BE's test tool, `POST /v1/sa/admin/test-payment-event`) and the QA approver available — BLOCKED otherwise. Prospect data from `config/blazeup/config.yaml` → `e2e.deal` (company / domain + a run token, country Viet Nam, seats capped at the picked plan's top tier, Actual ACV 1,200); tenant admin from `PROVISION_ADMIN_*` (.env), email plus-addressed per run. Baseline: "Active clients" on the portal dashboard. After step 2 the deal's approval chain AND mark-won approver are assigned to the SA UI user through the API, and before step 10 the commission's approval chain too (the SA drawers offer Approve / Mark as Won / Approve Commission only to the assigned approver; the deal is the partner's and the commission the system's, so the SA user is a legitimate approver).
**Test Steps:**
1. The partner registers the deal in the portal wizard (company, domain, country, contact → first plan, seats, close date → read the currency on the Summary, confirm → Submit Deal).
   → Expected: register POST 200/201; deal id returned; status `registered`.
2. The portal pipeline shows the deal Pending, tagged Referral.
   → Expected: on the dashboard's Pipeline Snapshot the card is in the PENDING column with the tag REFERRAL.
3. The SA opens the deal in Partners / Deals, writes a review note and clicks **Approve Deal**.
   → Expected: the row reads REGISTERED before and APPROVED after.
4. The portal pipeline shows the deal Approved.
   → Expected: the card is in the APPROVED column.
5. The SA reopens the deal, fills **WON DETAILS — TENANT ADMIN** (Actual ACV, Company Website, Industry, Admin First/Last Name, Admin Email, Admin Phone) and clicks **Mark as Won**.
   → Expected: the mark-won request answers 2xx; the row reads WON.
6. Wait until provisioning goes `awaited` → `resolved` (SA API — no screen shows it; polled every 30 s, up to 100 min).
   → Expected: `provisioningState` = `awaited` right after the win, then `resolved`; `wonTenantId` and `goLiveAt` stamped. The log records each state change and the minutes waited.
7. The portal pipeline shows the deal Won and the tenant under My Clients, with its ARR at signing.
   → Expected: the card is in the WON column; My Clients has the tenant, STATUS ACTIVE; ARR AT SIGNING = the Actual ACV entered in step 5 (1,200.00), in the currency the Summary named in step 1 — no conversion.
8. The dashboard counts the new client.
   → Expected: "Active clients" = baseline + 1.
9. A 1,200 USD client payment on the tenant (BE test tool, API); the partner opens Commissions.
   → Expected: the tool answers 200; ONE commission row for the invoice; the portal ledger lists it (C#…) as **ACCRUED** with its net amount (whole units).
10. The SA opens Partners → Commission (its first row is this commission), opens the drawer and clicks **Approve Commission**.
   → Expected: the row reads Accrued; the drawer Status turns **Approved**; API status `approved`.
11. The SA clicks **Mark as Paid** with a payment reference; the partner reopens Commissions.
   → Expected: drawer Status **Paid**, Payment Ref = the reference; the portal ledger row reads **PAID**.
**Teardown:** none on success — deal, tenant and commission stay on staging (`KEPT on staging (referral): deal … → tenant …; commission …` in the log). A run that stops before Won rejects (registered) or marks lost (approved) the deal.
**Expected (overall):** a Referral partner's deal goes from the portal wizard to a paid commission through both apps, and the partner sees every stage.
**Note:** Rebuilt 2026-11-06 (E2E split by partner type; was PARTNER_UI_E2E_DEAL_LIFECYCLE_002, same TC id 12060702): step 6 now WAITS for provisioning (win → resolved took 19–72 min on staging, 2026-11-02..16 — the delay itself is BUG-API-060) instead of failing after 90 s, and the commission leg runs (steps 9–11) now that `SA_INTERNAL_API_KEY` opens the payment tool. The amounts on the SA Commission page are not asserted here (BUG-UI-054; covered by SA_PARTNER_MODULE_029). **Not run yet.** 2026-11-16 (run_20261116_120934, run_20261116_121200): BLOCKED before step 1 both times — `https://stgsa.blazeup.ai/login` now goes to a Google sign-in ("Sign in with Google — to continue to Blazeup-Staging") instead of the BlazeUp email/password form, so the SA UI session cannot be opened (the SA API login still works; the partner portal login passed). This blocks every SA UI TC, not only this one; asked dev how automation should sign in to stgsa. API twin: PARTNER_API_E2E_REFERRAL_002.

### UI · E2E_RESELLER

The **Reseller** journey on the fixed Channel partner (`PARTNER_CHANNEL_*`, QA-AUTO Duncan PLC). Kept as it was — renamed only on 2026-11-06: dev is reworking the Reseller workflow (reseller registration answers 403 `capability_required` since ~2026-11-04), and the journey is rebuilt once that lands. File: `tests/blazeup/e2e/partner/test_reseller_ui.py`. Marked `e2e`. MSP is not covered yet (requirement 2.2 defines no deal type for MSP and PRD §7.3 MSP self-provisioning is not on the portal).

#### PARTNER_UI_E2E_RESELLER_001
**Test Description:** Reseller journey through both apps on the fixed Channel partner (`PARTNER_CHANNEL_EMAIL`, QA-AUTO Duncan PLC — a Channel partner registers Reseller deals): the partner registers a deal in the portal wizard, the SA approves it and marks it won in the SA Partners / Deals drawer, the tenant is provisioned, and the portal shows the deal moving through its pipeline, the tenant under My Clients and the new client on the dashboard.
**Setup (precondition):** Two browsers — partner portal (the account + its TOTP) and SA dashboard (SA UI user). Prospect data from `config/blazeup/config.yaml` → `e2e.deal` (company / domain + a run token, country Viet Nam, 10 seats — capped at the picked plan's top seat tier (a plan without overage refuses more at Mark as Won), Actual ACV $1,200); tenant admin from `PROVISION_ADMIN_*` (.env), email plus-addressed per run. Baseline: "Active clients" on the portal dashboard. After step 2 the deal's approval chain AND mark-won approver are assigned to the SA UI user through the API (the SA drawer offers Approve / Mark as Won only to the assigned approver; the deal was registered by the partner, so the SA user is a legitimate approver).
**Test Steps:**
1. The partner registers the deal in the portal wizard (company, domain, country, contact → first plan, seats, close date → read the currency on the Summary ("I confirm this deal is in <CURRENCY>"), confirm it → Submit Deal).
   → Expected: register POST 200/201; deal id returned; status `registered`.
2. The portal pipeline shows the deal as Pending, with its deal type.
   → Expected: on the dashboard's Pipeline Snapshot the deal's card is in the PENDING column with the tag the partner type fixes (RESELLER).
3. The SA opens the deal in Partners / Deals (row → drawer), writes a review note, clicks **Approve Deal**.
   → Expected: the row reads REGISTERED before and APPROVED after (the drawer closes itself after the action).
4. The portal pipeline shows the deal Approved.
   → Expected: the card is in the APPROVED column.
5. The SA reopens the deal, fills **WON DETAILS — TENANT ADMIN** (Actual ACV ($), Company Website, Industry, Admin First/Last Name, Admin Email, Admin Phone) and clicks **Mark as Won**.
   → Expected: the row reads WON.
6. The tenant is provisioned (SA API).
   → Expected: status `won`; `wonTenantId` stamped; `provisioningState='resolved'`.
7. The portal pipeline shows the deal Won and the tenant under My Clients, with its ARR at signing.
   → Expected: the card is in the WON column; My Clients has a row for the tenant id, STATUS ACTIVE; ARR AT SIGNING = the Actual ACV the SA entered in step 5 (1,200.00), in the currency the wizard Summary named in step 1 (its ISO code or symbol, e.g. ₹ for INR) — no conversion.
8. The dashboard counts the new client.
   → Expected: "Active clients" = baseline + 1.
**Teardown:** none on success — the deal and its tenant stay on staging (`KEPT on staging (Reseller): deal … → tenant …` in the log). A run that stops before Won rejects (registered) or marks lost (approved) the deal.
**Expected (overall):** a deal the partner registers can be approved and won by the SA on the UI, provisions a tenant, and the partner sees it through the pipeline, as a client (with the won amount in the deal's currency) and on the dashboard.
**Note:** Renamed only 2026-11-06 (E2E split by partner type; was PARTNER_UI_E2E_DEAL_LIFECYCLE_001, TC 12060701 — now TC 12061101); kept as it was until dev's Reseller rework lands, not re-run since. **Run 2026-11-04** (run_20261104_153318, after the D2 change): FAILED, but on two new causes before the D2 steps — Channel (_001): register → 403 "The partner is not enabled to register reseller deals." (`capability_required`; new reseller-qualification capability, not enabled on the shared Channel partner); Referral (_002): provisioning stays `awaited` (> 5 min, no `provisioningError`), so the tenant never reaches My Clients. API _002 step 4 stored `actualAcvCents` 1200 (the D2 fix). Changed 2026-11-03: a UI test checks UI values only — step 6 no longer asserts the BE field `actualAcvCents`; step 7 compares the My Clients ARR AT SIGNING with the Actual ACV typed at Mark as Won and the currency the wizard Summary showed. Amounts are whole units of the plan's currency, never converted (team decision, `PRD_CHANGES_vi.md` D2) — BUG-UI-030 is not a bug. Not re-run since the change. Previous run 2026-10-26 (deal `6adecc4545ad682428b6dc25` → tenant `000398`): every step passes except step 6 — **`actualAcvCents` = 1200 for Actual ACV ($) 1,200** (**BUG-UI-030**, the open unit question). The commission leg (payment → commission → paid) is not a step: no payment trigger is open to automation (`POST /v1/sa/admin/test-payment-event` answers 403), so the TC ends BLOCKED once every step passes. Changes 2026-10-26: the portal state is read from the dashboard **Pipeline Snapshot** (each stage's most recently active deals) — the Deals list is no longer sorted by recency, so a fresh deal is not reliably on its page 1; the KPI card is now labelled **"Active clients"** (was "Active Tenants"); step 2 also checks the deal-type tag. History: first run 2026-10-23 (deal `6adaf79b9a4ed92d0cec2c2f` → tenant `000388`). Selectors probed 2026-10-23: the Admin Phone picker defaults to the PROSPECT's country (+84), so a US number is refused client-side and Mark as Won sends nothing. API twin: PARTNER_API_E2E_RESELLER_001.

## 2. API

### API · AUTH_ACCESS_CONTROL

> Partner auth flows. Sessions minted self-contained from the SA side
> (`utils.partner_portal`). Auth endpoints (`/partner/auth/*`) return tokens + `/me`
> identity at the TOP LEVEL (no `data` wrapper). Not resource-creates → no
> duplicate-create idempotency; each TC embeds its own negative (rejection/invalidation).

#### PARTNER_API_AUTH_ACCESS_CONTROL_001
**Test Description:** Valid partner JWT authorizes a partner-scoped request.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
1. SA creates a partner.
2. SA approves the partner (pending → active).
3. SA invites a partner user (returns email + tempPassword).
4. Log in as that user → obtain a partner JWT.
**Test Steps:**
1. GET /partner/auth/me with the partner JWT.
   → Expected: 200, identity (userId + email) returned.
**Expected (overall):** A valid partner JWT authorizes partner-scoped requests.
**Note:** PASSED 2026-11-03 (run_20261103_105323) on a fixed test member. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED — verified 2026-06-25. No sa-plans dependency.

#### PARTNER_API_AUTH_ACCESS_CONTROL_002
**Test Description:** Non-partner / missing token on the partner API is unauthorized.
**Test Steps:**
1. GET /partner/auth/me with no token → 401.
2. GET /partner/auth/me with a non-partner (SA admin) token → 401.
**Expected (overall):** Missing / non-partner tokens are rejected (401).
**Note:** PASSED — verified 2026-06-25. (Approximates "tenant JWT" with the SA admin token — a non-partner token.) No sa-plans dependency.

#### PARTNER_API_AUTH_ACCESS_CONTROL_003
**Test Description:** Cross-partner access — a partner JWT cannot read another partner's deal (tenant isolation).
**Setup (precondition):**
1. Partner A = the fixed Referral partner registers a deal; capture its id.
2. Partner B = the fixed Channel partner (`PARTNER_CHANNEL_*`), in its own session.
**Test Steps:**
1. Partner B calls GET /partner/portal/deals/{A_deal_id}.
   → Expected: refused with **404** (preferred — hides existence) or **403** — never 400 — and A's deal is NOT in the body.
**Expected (overall):** A partner cannot access another partner's deal — refused, no data leak.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED — verified 2026-07-23. Rule-5 cross-entity case. BE now returns **404** for cross-partner access (hides the resource's existence); the earlier gap (400 mislabel) is fixed. Tenant isolation holds (no data leak). `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_AUTH_ACCESS_CONTROL_004
**Test Description:** Partner MFA is role-based: an ADMIN cannot get a session with its password alone (login answers a 2FA challenge; the challenge is no session; a wrong code is refused; the current code opens the session), while a non-admin with 2FA off gets its session from the password.
**Setup (precondition):** The fixed Referral admin (`PARTNER_REFERRAL_*`, TOTP enrolled) and the fixed Referral Viewer test member (`test_members.referral`, 2FA off, reset by SA). BLOCKED when the Referral credentials are not set.
**Test Steps:**
1. Admin login with the right password.
   → Expected: 2xx with `mfaRequired` true, `method` totp, a `challengeToken`, NO `accessToken`.
2. GET /auth/me with the challenge token.
   → Expected: 401 — the challenge is not a session.
3. POST /auth/mfa/verify with a wrong code.
   → Expected: 401, no token.
4. POST /auth/mfa/verify with the current code (a fresh 30 s window).
   → Expected: 2xx with an `accessToken`; /auth/me → role admin, `mfaEnrolled` true.
5. Viewer login with its password.
   → Expected: an `accessToken` straight away, no `mfaRequired`; /auth/me → role viewer, `mfaEnrolled` false.
**Teardown:** none — nothing is changed (the admin's 2FA is never disabled).
**Expected (overall):** the second factor gates every admin session; non-admins choose.
**Note:** PASS 2026-11-17 (TC 2061004). Unblocked by the role-based answer to OQ-14 (dev, 2026-11-01: admin 2FA is mandatory and cannot be switched off — "Disable" re-enrols; other roles may turn it off). The admin login ends the Referral account's other sessions — the `referral_portal` fixture signs in again on 401.

#### PARTNER_API_AUTH_ACCESS_CONTROL_005
**Note (BLOCKED):** MSP scope guard (PRD §9.2): an MSP partner accessing a managed tenant's payroll/salary/health data must be forbidden (403). No API surface in the Partner Platform to exercise it — payroll data lives in a separate HR/tenant service (the core product's Payroll module), outside sa-partners-api/sa-auth-api/connectors-api (grep of all 3 live specs → 0 payroll/salary endpoints, re-verified 2026-07-22). Also needs an MSP partner + a managed tenant, and MSP tenant provisioning is itself blocked (CLIENT_HEALTH_MSP_006). Unblock when a payroll surface + MSP scope are reachable from this domain.

#### PARTNER_API_AUTH_ACCESS_CONTROL_006
**Note (BLOCKED):** MSP scope guard (PRD §9.2: "Export data ❌"): an MSP partner exporting a managed tenant's employee records must be forbidden. No API surface in the Partner Platform to exercise it — there is no employee-export endpoint here (the only export is `/v1/sa/audit-logs/export`, i.e. the SA audit log, unrelated); employee records live in a separate HR/tenant service. Same dependency as _005 (needs MSP partner + managed tenant, itself blocked). Unblock when an employee-export surface + MSP scope are reachable from this domain.

#### PARTNER_API_AUTH_ACCESS_CONTROL_007
**Test Description:** Valid refresh token issues a new access token (no re-login).
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. POST /partner/auth/refresh with the captured refresh token.
   → Expected: 200, a new accessToken (different from the original).
2. The new access token authorizes GET /partner/auth/me.
   → Expected: 200.
3. POST /partner/auth/refresh with an invalid refresh token.
   → Expected: 401.
**Expected (overall):** Refresh mints a working new access token; invalid refresh rejected.
**Note:** PASSED 2026-11-03 (run_20261103_105323) on a fixed test member. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED — re-verified 2026-10-14. It failed on 2026-10-13/14 with "the refreshed access token must differ": a TEST timing flaw, not a defect. The access JWT carries only `iat` (whole seconds), `exp`, `sid` and `type` — no `jti` — so a token re-issued within the same second as the login is byte-identical. Probe: 1 s apart the tokens differ and the replaced refresh token is refused (401), so rotation works. The test now waits 1.1 s before refreshing. No sa-plans dependency.

#### PARTNER_API_AUTH_ACCESS_CONTROL_008
**Test Description:** Logout invalidates the refresh token.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. POST /partner/auth/logout with the access token.
   → Expected: 200/204.
2. POST /partner/auth/refresh with the (now-invalidated) refresh token.
   → Expected: 401.
**Expected (overall):** After logout the refresh token can no longer mint an access token.
**Note:** PASSED 2026-11-03 (run_20261103_105323) on a fixed test member. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED — verified 2026-06-25. No sa-plans dependency.

#### PARTNER_API_AUTH_ACCESS_CONTROL_009
**Test Description:** Change password updates credentials (new works, old fails).
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. POST /partner/auth/change-password with a WRONG currentPassword.
   → Expected: 401 ("Current password is incorrect").
2. POST /partner/auth/change-password with the correct currentPassword.
   → Expected: 200/204.
3. Log in with the NEW password.
   → Expected: 200/201 + accessToken.
4. Log in with the OLD password.
   → Expected: 401.
**Expected (overall):** Password change rejects a wrong current; new credentials work, old are rejected.
**Note:** PASSED 2026-11-03 (run_20261103_105323) on a fixed test member. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: FAILED by design (`be_gap`, excluded from merge gate; **BUG-API-045**) — verified 2026-10-14. Steps 1-3 pass. Step 4: the old password IS refused, but with **400** "Invalid credentials" instead of **401**. It was 401 until 2026-10-09 (PASSED then), and the rest of the partner auth module still answers 401 (wrong current password in step 1, invalid refresh token, missing token). Same cause fails PARTNER_API_PARTNER_TEAM_005. No sa-plans dependency.
#### PARTNER_API_AUTH_ACCESS_CONTROL_010
**Test Description:** A partner user requests a self-service password reset (POST /sa-partners-api/v1/partner/auth/forgot-password). Proven by effect, no mailbox needed: the password that worked a moment ago must stop working.
**Setup (precondition):** A fixed test member (the Sales member of `test_members.run_on`, config/blazeup/config.yaml), reset by SA (enable → unlock → new temp password) and signed in — the next test using it resets it again, so rotating its password here costs nothing. Spends ONE call against the shared per-IP rate budget.
**Test Steps:**
1. Log in with the password SA just reset.
   -> Expected: HTTP 200 — otherwise the fixture is broken, not the endpoint.
2. POST forgot-password for that email.
   -> Expected: the fixed generic message "If an account exists for that email, we've sent password-reset instructions."; the body carries no tempPassword/accessToken/refreshToken/newPassword.
3. Log in again with the OLD password.
   -> Expected: refused — the credential was rotated before the mail was sent.
**Teardown:** none (the member is reset by whichever test uses it next).
**Expected (overall):** the reset actually rotates the credential and leaks nothing.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASSED, old password → 401. This endpoint was recorded "không build được — không đọc được inbox" on 2026-09-16; that was wrong. `forgotPassword` rotates the password and only THEN mails it (`partner-auth.service.ts:798` → `generateTempPassword` → `updateUserPassword`), so the effect is observable exactly as PARTNER_TEAM_005 proves the admin-driven reset. A reset endpoint that echoed the new credential back would be worse than useless, which is why step 2 checks the body rather than only the status.

#### PARTNER_API_AUTH_ACCESS_CONTROL_011
**Test Description:** Negative/security counterpart of _010: user enumeration, malformed input, and the rate limit.
**Setup (precondition):** A registered address: the Finance fixed test member of `test_members.run_on` (not the Sales one _010 uses — step 4 spends this address's per-email reset budget). Spends up to 8 calls against the per-IP budget.
**Test Steps:**
1. POST forgot-password with email='not-an-email'.
   -> Expected: HTTP 400 from DTO validation.
2. POST for a REGISTERED email, then for an unknown one, and compare.
   -> Expected: the same status code AND the same body — any observable difference is a user-enumeration oracle. The service returns early for an unknown user ("silent no-op: no email, no write, no audit") and the controller never branches on the outcome.
3. Repeat the request for one address until it is refused.
   -> Expected: HTTP 429 within the documented 5-per-email window.
**Teardown:** none.
**Expected (overall):** the endpoint reveals no accounts and cannot be used to flood an address.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASSED — 429 after 5 requests; registered and unknown emails indistinguishable. WARNING for whoever runs this: the quota is ALSO per client IP (20 per 15 minutes) and shared by everything behind that address. This module spends ~9 calls a run, so two back-to-back runs fit but a third inside the same window starts seeing 429s. The TC is written to treat an early 429 as proof the limit exists rather than as a failure, and reports UNPROVEN for step 2 if the budget ran out before it could compare.

> **v26 auth hardening (added 2026-10-20, PR #146).** _012.._016 cover the behaviours the BE guide §1.2–§1.4 introduced. Every one of them provisions its OWN partner + user, because they revoke sessions and suspend a partner on purpose — sharing an account with another test would break that test. Measured 2026-10-20: refresh tokens are single-use; a reuse of a replaced token **within 30 s** fails alone (the two-tab race) while **after 30 s** it revokes the whole session (suspected theft); suspending a partner kills its users' sessions on the next request. All behaved exactly as documented — no defect found.

#### PARTNER_API_AUTH_ACCESS_CONTROL_012
**Test Description:** The two-tab race. Tab A refreshes; tab B, a moment later, refreshes with the token A has just replaced. That second call must be refused — refresh tokens are single-use — but it must NOT take the session down with it, because the user did nothing wrong: tab A holds a perfectly good new pair. If this answered with a full revoke, every user with two tabs open would be logged out at random. It also pins the in-flight rule: the OLD access token keeps working until it expires, so requests already on the wire when the refresh lands do not fail.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. Setup: a fixed test member, logged in.
   → Expected: login returns an access + refresh token pair.
2. A refresh returns a NEW pair and retires the old refresh token.
   → Expected: HTTP 200 with both tokens, and the new refresh token differs from the old one (it was rotated). Waits 1.1 s first, because the access JWT carries `iat` in whole seconds.
3. Reusing the replaced token at once is refused.
   → Expected: 401 — refresh tokens are single-use.
4. The session SURVIVES the losing tab's reuse.
   → Expected: the new access token AND the old in-flight access token both still authorize (`GET /auth/me` → 200).
5. The winning pair keeps refreshing normally.
   → Expected: the new refresh token refreshes again with 200.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** A reuse inside the 30 s grace window fails alone; the session survives.
**Note:** PASSED 2026-11-03 (run_20261103_105323) on a fixed test member. Revoking the member's session on purpose is safe: the next test resets it anyway. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-20).

#### PARTNER_API_AUTH_ACCESS_CONTROL_013
**Test Description:** Outside the grace window a reuse is no longer a tab race — the legitimate client had plenty of time to store the new pair, so somebody else holds the old token. The BE treats that as theft and revokes the WHOLE session: every token minted for that login dies, including the "good" new pair, and the user must sign in again. This is the property that makes a stolen refresh token detectable instead of silently usable for seven days. Waits just over 30 seconds on purpose.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. Setup: a fixed test member, logged in.
   → Expected: login returns an access + refresh token pair.
2. Refresh once, then wait past the grace window.
   → Expected: the refresh returns a new pair; the test then waits 31 s.
3. Reusing the replaced token is refused.
   → Expected: 401.
4. …and the WHOLE session is now revoked.
   → Expected: the new access token, the old access token and the NEW refresh token all answer 401.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** A late reuse of a replaced refresh token revokes every token of that login.
**Note:** PASSED 2026-11-03 (run_20261103_105323) on a fixed test member. Revoking the member's session on purpose is safe: the next test resets it anyway. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-20). Measured: after the late reuse the new access token answers 401 "Partner session is no longer valid".

#### PARTNER_API_AUTH_ACCESS_CONTROL_014
**Test Description:** Before v26, suspending a partner never touched its users, so they kept full access — including commissions and bank details — for as long as their tokens lived. Now the users' NEXT request must fail, their refresh token must die with it, and they must not be able to simply log in again. A repeat suspend is documented as safe and is covered too, because "suspend again" is the instruction the FE gives when revocation partly fails.
**Setup (precondition):** The FIXED partner kept only for this TC — `test_members.suspend_target` (QA-AUTO Suspend Target, PAR-062205) — active (reactivated first if a previous run left it suspended); its viewer member `+qa-suspend-1` (activated by hand once, by mail) reset through the SA API and logged in, session confirmed working.
**Test Steps:**
1. Setup: the suspend-target member, logged in.
   → Expected: `GET /auth/me` answers 200 before anything is suspended.
2. SA suspends the partner → 201, revocation reported clean.
   → Expected: `POST /v1/sa/partners/{id}/deactivate` answers 201, the partner reads `status: suspended`, and `sessionRevocationFailed` is absent.
3. The user's live session is refused on its NEXT request.
   → Expected: the live access token answers 401 and the refresh token answers 401.
4. The user cannot simply log in again.
   → Expected: a fresh login is refused with 4xx. Only the status is asserted — the message is planned to change (§5).
5. Suspending again is safe.
   → Expected: a repeat deactivate answers 2xx.
**Teardown:** Reactivate the partner (`POST /v1/sa/partners/{id}/reactivate`) — always, even when a step fails. Never delete it.
**Expected (overall):** Suspending a partner ends its users' sessions and blocks re-entry.
**Note:** PASSED 2026-11-27 twice in a row (run_20261127_194229 is the second): suspend → /me and refresh 401, re-login 400, repeat suspend 201, teardown reactivate 201; the member signs in again on the next run. Unblocked 2026-11-27: SA reset-password refuses a never-activated invitee (409 "This user has not activated their account yet"), but a suspended partner CAN be reactivated (route read from the SA_PARTNER_MODULE_016 trace), so one hand-activated member on a dedicated partner serves every run. Until that member is activated the TC reports BLOCKED ("was never activated"). Earlier: BLOCKED (manual) since 2026-11-03: suspending needs a THROWAWAY partner whose user can sign in, a fresh user signs in only after the e-mailed activation, and no fixed partner may be suspended (there is no route back). The TC skips before creating anything, so it costs no invite. Earlier: PASSED (2026-10-20). Observed but deliberately NOT asserted: the re-login at step 4 answers 400 "Partner account is inactive", which tells a caller the account exists and is inactive. The BE guide §5 lists "login errors become uniform (no 'account not active' hint)" as planned work, so this is tracked as a known, scheduled change rather than a defect.

#### PARTNER_API_AUTH_ACCESS_CONTROL_015
**Note (BLOCKED — no endpoint, 2026-10-20):** Intended to prove "role and partner come from the database on every request, so a role change takes effect on the next request" (BE guide §1.2). It cannot be exercised: there is no route that changes a partner user's role. The OpenAPI spec has no `PATCH …/role` and no PATCH on `/v1/sa/partner-users/{id}` or `/v1/partner/directory/users/{id}`, and the BE guide §5 lists "Change a partner user's role (`PATCH .../role`, SA and partner admin)" under **Coming next — not shipped**. Unblock when that route ships: change a logged-in user's role and assert its very next request carries the new permissions without a re-login.

#### PARTNER_API_AUTH_ACCESS_CONTROL_016
**Test Description:** A pending partner has not been vetted and a suspended one has been stopped — neither may claim a new prospect, because a registered deal is a claim on a future commission. The rule lives on the deal route rather than in the token, so it is checked from the SA side, which is NOT blocked by the partner's own 401: SA registering on a suspended partner's behalf must still be refused. Negative by nature; the positive counterpart is every deal TC that registers against an ACTIVE partner (e.g. PARTNER_API_DEAL_REGISTRATION_PIPELINE_001).
**Setup (precondition):** A PENDING partner (seeded, never approved), a SUSPENDED partner (seeded, approved, then deactivated — the rule is on the deal route, so it needs no user and no invite) and a published billing plan.
**Test Steps:**
1. Setup: a PENDING partner, a SUSPENDED partner and a plan.
   → Expected: both partners exist in their stated states.
2. Registering for the PENDING partner is refused 403.
   → Expected: `POST /v1/sa/deals` answers 403.
3. Registering for the SUSPENDED partner is refused 403.
   → Expected: `POST /v1/sa/deals` answers 403.
**Teardown:** Delete both partners.
**Expected (overall):** Neither a pending nor a suspended partner can register a deal.
**Note:** PASSED 2026-11-03 (run_20261103_105323); the suspended partner no longer gets a user (no invite). Earlier: PASSED (2026-10-20). Both answer 403 "Partner account is not active".

### API · DEAL_REGISTRATION_PIPELINE

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_001
**Test Description:** Happy-path deal registration on POST /v1/sa/deals — valid payload creates a 'registered' deal with a protection window.
**Setup (precondition):** SA creates a partner; pick a published billing plan and read its currency; build the deal payload (all fields, `currency` = the plan's currency).
**Test Steps:**
1. POST /v1/sa/deals with all fields (partnerId, planId, dealType='referral', prospect*, ACV, currency, closeDate, notes) → register the deal.
   → Expected: request sent.
2. Verify the deal is accepted + persisted.
   → Expected: HTTP 201 (envelope statusCode 200); success message; server-assigned _id.
3. Verify EVERY submitted field is stored (no silent mutation).
   → Expected: all fields echoed; expectedCloseDate preserves the requested date.
4. Verify lifecycle.
   → Expected: status 'registered', protectionExpiresAt set, conflictStatus 'none'.
5. GET /v1/sa/deals/{id} (persistence).
   → Expected: same deal returned, status 'registered'.
**Teardown:** delete the parent partner (deals have no delete endpoint).
**Expected (overall):** Deal registered with all fields persisted exactly, protection window opened, retrievable.
**Note:** PASSED (2026-10-20) — full-param echo-check + lifecycle + persistence (rule-6). Until 2026-10-20 the payload hardcoded `currency: "USD"` whatever the plan, so a deal on the INR plan was stored and listed as USD (deal 81C88370 shows "USD 1,829,660.49"); it now sends the plan's own currency. `estimatedAcvCents` is still a random value: the BE stores the ACV it is sent (confirmed by BE — the wizard computes it, the BE only saves it).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_002
**Test Description:** Register a reseller deal — billing model 'reseller' is stored.
**Setup (precondition):** SA creates a partner; pick a published billing plan; build a deal payload with dealType='reseller'.
**Test Steps:**
1. POST /v1/sa/deals (register the reseller deal).
   → Expected: accepted (HTTP 201, envelope statusCode 200) + server-assigned _id.
2. Verify billing model stored + fields echoed.
   → Expected: stored dealType == 'reseller'; all other fields echoed unchanged; expectedCloseDate date preserved.
3. Verify lifecycle + retrievable (GET /v1/sa/deals/{id}).
   → Expected: status 'registered', protectionExpiresAt set; fetched deal keeps dealType 'reseller'.
**Teardown:** delete the parent partner.
**Expected (overall):** Reseller deal registered; dealType='reseller' IS the stored billing model (no separate field).
**Note:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_003
**Test Description:** Register a co-sell deal — co-sell metadata is stored.
**Setup (precondition):** SA creates a partner; pick a published billing plan; build a deal payload with dealType='co_sell'.
**Test Steps:**
1. POST /v1/sa/deals (register the co-sell deal).
   → Expected: accepted (HTTP 201, envelope statusCode 200) + server-assigned _id.
2. Verify co-sell metadata stored + fields echoed.
   → Expected: stored dealType == 'co_sell'; all other fields echoed unchanged; expectedCloseDate date preserved.
3. Verify lifecycle + retrievable (GET /v1/sa/deals/{id}).
   → Expected: status 'registered', protectionExpiresAt set; fetched deal keeps dealType 'co_sell'.
**Teardown:** delete the parent partner.
**Expected (overall):** Co-sell deal registered; dealType='co_sell' IS the stored metadata. The 70/30 split is computed downstream (_011, blocked) — out of scope here.
**Note:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_004
**Test Description:** Deal protection: a second partner registering the same prospect is flagged as a conflict.
**Setup (precondition):** SA creates two partners; pick a published billing plan; build one shared prospect identity (name + email) used by both.
**Test Steps:**
1. Partner 1 registers the deal first.
   → Expected: deal A accepted, conflictStatus 'none' (no prior deal).
2. Partner 2 registers the SAME prospect.
   → Expected: HTTP 201 (deal B still created, not rejected); conflictStatus 'flagged'; conflictingDealIds includes deal A's id.
3. GET /v1/sa/deals/{id} on deal B.
   → Expected: conflictStatus still 'flagged' (persisted).
**Teardown:** delete both partners.
**Expected (overall):** Cross-partner same-prospect deal is created but flagged against the first deal (queued for conflict resolution).
**Note:** PASSED. Distinct from the SAME partner re-registering the same prospect → hard 400 duplicate (_022).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_005
**Intent:** CRON — protection expiry with recent activity → auto-extend the protection window once.
**Note (BLOCKED):** No API surface. This is a scheduled background job (CRON) — protection auto-extension fires on the server's timer when a deal shows recent activity near expiry. There is no endpoint to trigger it on demand and no deterministic way to fast-forward the clock from a test, so the effect cannot be observed within a test run. Revisit if BE exposes a manual "run job" / time-travel hook. (P1 / Critical in the plan.)

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_006
**Intent:** CRON — protection expiry WITHOUT recent activity → the deal expires.
**Note (BLOCKED):** Time-driven CRON job (protection-expiry sweep). When the protection window (tier-based: 60d Select / 90d Advanced / 120d Premier) elapses with NO recent activity, the deal must transition to 'expired'. No on-demand job-trigger endpoint and no test clock on staging → the expiry window cannot be fast-forwarded and the sweep cannot be run on demand, so the transition can't be observed. Unblock when BE exposes a manual "run protection-expiry job" trigger or a test clock / backdating of protectionExpiresAt.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_007
**Intent:** CRON — a deal already auto-extended once must NOT be auto-extended a second time (cap enforced).
**Note (BLOCKED):** Time-driven CRON job. Verifying "no second auto-extend" needs a deal that was already auto-extended once (the outcome of _005) AND a second expiry cycle to elapse — both require the scheduled protection-expiry job to run + clock control to reach the second expiry, neither of which exists on staging. Depends on _005. Unblock when BE exposes a manual job trigger or a test clock / backdating.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_008
**Test Description:** Approve a registered deal (POST /v1/sa/deals/{id}/approve): status → approved, reviewer stamped; rate + rate-table version expected.
**Setup (precondition):** SA creates a partner; register a deal; confirm status 'registered'.
**Test Steps:**
1. Approve the registered deal (reviewNotes='QA-AUTO approve').
   → Expected: accepted (HTTP 201, envelope statusCode 200); status 'approved'.
2. Verify the reviewer is stamped.
   → Expected: reviewedAt + reviewedBy present.
3. Verify rate + rate-table version are stamped (per plan).
   → Expected: rate + rateTableVersion present in the response. **Currently FAILS** — neither is exposed.
**Teardown:** delete the parent partner.
**Expected (overall):** Deal approved + reviewer stamped; rate / rate-table-version stamping pending BE.
**Note:** PASSED — re-verified 2026-08-10 (TC 2060208); previously FAILED by design (`be_gap`, **BUG-API-002**, now Closed). The `be_gap` marker was removed and this TC is back inside the merge gate. Original gap, kept for history: rate/rateTableVersion are NOT in the deal API response and no commission is created at approve. Confirm with BE: stamped internally (not serialized) / different stage (deal win) / unimplemented.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_009
**Test Description:** Resolve a flagged deal conflict (POST /v1/sa/deals/{id}/resolve-conflict): decision + reasoning are stamped and immutable.
**Setup (precondition):** SA creates two partners; both register the SAME prospect so the second deal (deal B) is 'flagged'.
**Test Steps:**
1. Resolve the conflict (decision='resolved_for_partner', reasoning) — decision + reasoning are stamped.
   → Expected: HTTP 201 (envelope statusCode 200); conflictStatus='resolved_for_partner'; conflictResolution{decision, reasoning, resolvedBy, resolvedAt} stamped and matches what was sent.
2. Immutability: a second resolve with a different decision/reasoning.
   → Expected: rejected (4xx); message explains the deal is no longer in FLAGGED conflict state.
3. Re-read GET /v1/sa/deals/{id}.
   → Expected: decision + reasoning are still the original (unchanged) — immutable.
**Teardown:** delete both partners.
**Expected (overall):** Conflict resolved once; decision + reasoning are immutable.
**Note:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_010
**Test Description:** Approving a deal emits a partner.deal.approved event (the CRM-sync trigger).
**Setup (precondition):** SA creates a partner; register a deal (status 'registered').
**Test Steps:**
1. Approve the deal.
   → Expected: status 'approved'.
2. Verify a 'deal approved' event is published to the audit log (GET /v1/sa/audit-logs, retry up to 3× for eventual consistency).
   → Expected: an event whose action mentions deal + approve references this deal id, and its `after.status == 'approved'` (records the registered→approved transition).
**Teardown:** delete the parent partner.
**Expected (overall):** Deal-approved event is published. CRM owner/stage update is a downstream service (connectors/CRM Integration), out of scope.
**Note:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_011
**Note (BLOCKED):** Not automated — was mislabeled PASSED/Auto=YES (false-green), corrected to BLOCKED. The co-sell 70/30 split is computed DOWNSTREAM; at register time the deal record carries no split field (verified via _003) and there is no API to read the computed split, so the 70/30 default cannot be asserted. Same dependency family as _012. Unblock when BE exposes the computed split (or a split-calc API).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_012
**Note (BLOCKED):** Depends on the co-sell split-calculation engine (feature _011), which is downstream and not exposed as an API — there is no endpoint to submit a co-sell split override, so the "override at/below $100K ACV is not accepted" rule cannot be exercised (threshold is ABOVE $100K ACV). Unblock when BE exposes the split-override API.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_013
**Test Description:** Resolving the FLAGGED deal FOR its partner (decision=resolved_for_partner, citing the prospect's confirmation) makes that deal the winner and automatically flips the conflicting deal to the loser; both keep status 'registered'.
**Setup (precondition):** SA creates two partners; both register the SAME prospect (name+email) → deal A (first) + deal B (second, flagged).
**Test Steps:**
1. Resolve the flagged deal B FOR its partner (decision='resolved_for_partner', reasoning cites prospect confirmation).
   → Expected: HTTP 201 (envelope statusCode 200); deal B conflictStatus='resolved_for_partner'; conflictResolution recorded.
2. Check the conflicting deal A (GET by id) — auto-flipped to the loser.
   → Expected: deal A conflictStatus='resolved_against_partner'.
3. Re-read the winner deal B (GET by id) — outcome persists.
   → Expected: deal B still 'resolved_for_partner' and status 'registered'.
**Teardown:** delete both partners.
**Expected (overall):** the confirmed partner wins the conflict and the other deal is flipped to the loser.
**Note:** PASSED. Decision/reasoning immutability is covered by _009; negative resolve inputs by _029.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_014
**Note (BLOCKED):** No distinct API surface. resolve-conflict (POST /v1/sa/deals/{id}/resolve-conflict) is an SA-manual decision (enum resolved_for_partner|resolved_against_partner); it accepts no "prospect unreachable" signal and applies no automatic "first-registered-wins" tiebreaker. The only executable path (SA manually resolving for the earlier deal) is mechanically identical to _013 → nothing distinct to assert. Unblock if BE implements an automatic tiebreaker; otherwise covered by _013.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_015
**Note (BLOCKED):** Depends on tenant-provisioning + commission infrastructure not reachable from this test domain. Verifying "no registration → no attribution/commission" requires POST /internal/tenants/provision (internal-only), reading tenant.attribution.partnerId == null, asserting no partner_commissions row, and confirming no blazeup.partner.commission.earned event — none exposed to QA here. Negative companion of PARTNER_API_006 (§3 Scenario I). Unblock when the provisioning endpoint + commission/event verification become available.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_016
**Test Description:** SA manually extends a registered deal's protection window (POST /v1/sa/deals/{id}/extend-protection, body addedDays + reasoning).
**Setup (precondition):** SA creates a partner; pick a published plan; register a deal and capture its current protectionExpiresAt (old expiry).
**Test Steps:**
1. SA extends the protection window (addedDays=30 + reasoning).
   → Expected: accepted (HTTP 201, envelope statusCode 200); message confirms the extension.
2. Verify the window moved later by the requested days.
   → Expected: new protectionExpiresAt > old; delta is EXACTLY 30 days; deal stays 'registered'.
3. Verify the new window persists (GET /v1/sa/deals/{id}).
   → Expected: persisted protectionExpiresAt == the extended value.
**Teardown:** delete the parent partner.
**Expected (overall):** SA manual extension pushes the protection window out by exactly the requested days.
**Note:** PASSED. Window extends by exactly addedDays from the OLD expiry (e.g. +30d: 2026-08-29 → 2026-09-28). Plan frames this as a queued partner request, but the implemented endpoint is a DIRECT SA extension (applied immediately) — confirm with BE whether a separate queued partner-request flow is also expected.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_017
**Note (BLOCKED):** Needs a 90-day clock staging can't provide. "Re-registering a conflict-lost prospect is accepted after 90 days (when no close exists)" requires a conflict-lost deal whose loss is 90+ days old; createdAt/lostAt are server-assigned and cannot be backdated, and there is no test clock/fast-forward. The negative companion ("reject re-registration BEFORE 90 days") IS buildable now as a separate TC. Unblock when BE provides a test clock or backdating.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_018
**Test Description:** SA marks an approved deal as won (POST /v1/sa/deals/{id}/win, WinDealDto = tenant-provisioning intake): status → 'won', actualAcvCents + intake stored, and a partner.deal.won event is emitted (tenant provisioning + commission are downstream/async).
**Setup (precondition):** SA creates a partner; register a deal; approve it (status 'approved'); build the win intake (companyWebsite, industry, admin*, tenantDomain, region, billingCycle, actualAcvCents…).
**Test Steps:**
1. Mark the approved deal as won (capture tenant-provisioning intake).
   → Expected: accepted (HTTP 201, envelope statusCode 200); status 'won'; confirm message.
2. Verify the won deal stores actualAcvCents + the submitted intake fields.
   → Expected: actualAcvCents echoed; companyWebsite/industry/adminFirstName/adminLastName/tenantDomain stored as sent.
3. Verify a 'partner.deal.won' audit event is emitted (approved → won).
   → Expected: an audit entry (action 'partner.deal.won') for this deal with after.status == 'won'.
4. Verify the won status persists (GET /v1/sa/deals/{id}).
   → Expected: status 'won', actualAcvCents persisted.
**Teardown:** delete the parent partner.
**Expected (overall):** An approved deal transitions to 'won' with the intake stored and a won-event emitted; tenant provisioning + commission are downstream (async — the commission does not appear synchronously in /v1/sa/commissions), out of scope here.
**Note:** PASSED. Approve now requires `planId` (ApproveDealDto changed — client auto-resolves it). Win response message: "Deal marked as won; tenant provisioning kicked off". Negative/illegal-state counterpart is _034.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_019
**Test Description:** SA marks an approved deal as lost (POST /v1/sa/deals/{id}/lose). Losing requires the deal to be 'approved' first.
**Setup (precondition):** SA creates a partner; pick a plan; register a deal and approve it (status 'approved').
**Test Steps:**
1. Mark the deal as lost (notes).
   → Expected: accepted (HTTP 201, envelope statusCode 200); status becomes 'lost'.
2. Verify the lost status persists (GET /v1/sa/deals/{id}).
   → Expected: fetched deal status still 'lost' (re-read up to 5 times, 1 s apart).
**Teardown:** delete the parent partner.
**Expected (overall):** An approved deal transitions to 'lost' (partner notification is downstream, out of scope).
**Note:** PASSED. Negative/illegal-state counterpart is _032. Since 2026-10-27 step 2 polls: the lose response already reads 'lost' while the write lands ~1 s later (run_20261027_000201: a GET 0.3 s after the 201 read 'approved', `closedAt` was stamped 0.95 s after it; failed 3 of 7 runs 2026-10-20…27). Accepted as eventual consistency by QA, not filed as a bug.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_020
**Test Description:** SA retrieves a single deal by id (GET /v1/sa/deals/{id}) — full record.
**Setup (precondition):** SA creates a partner; pick a plan; register a deal and capture its id.
**Test Steps:**
1. GET the deal by id.
   → Expected: HTTP 200 (envelope statusCode 200); the returned id matches the requested deal.
2. Verify the full record.
   → Expected: required fields present (partnerId, dealType, prospectName, prospectCountry, estimatedAcvCents, status, protectionExpiresAt, conflictStatus); status 'registered'; no sensitive field (password/token/secret) is leaked.
**Teardown:** delete the parent partner.
**Expected (overall):** Get-by-id returns the full, correct deal record with no sensitive leak.
**Note:** PASSED. Negative (ghost/malformed id) counterpart is _031.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_021
**Test Description:** Negative counterpart of register (_001): every invalid/incomplete payload must be rejected with 4xx + a descriptive message and create no deal. All cases run (failures collected) so one gap never hides the others.
**Setup (precondition):** SA creates a partner; pick a published plan (valid baseline payload). FK-absence proof (rule 3): GET the ghost planId 'no-such-plan-qa' and assert it returns 4xx (genuinely absent) before using it below.
**Test Steps:** (each case = one POST /v1/sa/deals with the baseline payload mutated; expected 4xx + message hint)
1. Missing partnerId → 4xx, message mentions "partner".
2. Missing dealType → "dealtype must be one of".
3. Invalid dealType ('wholesale') → "dealtype must be one of".
4. Missing prospectName → "prospectname".
5. Missing prospectCountry → "prospectcountry".
6. Invalid prospectEmail ('not-an-email') → "must be an email".
7. Missing estimatedAcvCents → "estimatedacvcents".
8. Negative ACV (-100) → "must not be less than".
9. Missing expectedCloseDate → "iso 8601".
10. Bad date format ('31-12-2026') → "iso 8601".
11. Ghost partnerId (000000000000000000000000) → "not found".
12. Ghost planId ('no-such-plan-qa', verified absent above) → **404**, message mentions "plan".
**Teardown:** delete the parent partner (removes any deal accidentally created by the planId gap).
**Expected (overall):** Every invalid register payload is rejected with a clear message and no deal is created; planId should be validated against the catalog.
**Note:** PASSED — verified 2026-07-23. BE fixed the gap (case 12): a non-existent planId is now rejected with **404** (was accepted 201). All 12 cases pass. `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_022
**Test Description:** Idempotency/duplicate counterpart of _001: the SAME partner registering the SAME prospect twice is rejected (no second deal).
**Setup (precondition):** SA creates one partner; pick a published plan; build a unique prospect identity reused for both register calls.
**Test Steps:**
1. First registration by the partner succeeds.
   → Expected: HTTP 201, server-assigned id, conflictStatus 'none'.
2. The SAME partner re-registers the SAME prospect (name+email).
   → Expected: HTTP 400, message contains "already exists".
3. Verify no second deal was created (inspect the rejected response body).
   → Expected: no deal id (_id/id) in the body — hard reject, not the flagged path.
**Teardown:** delete the parent partner.
**Expected (overall):** Same-partner duplicate is a hard 400 reject; distinct from _004 (a DIFFERENT partner → 201 + conflictStatus 'flagged').
**Note:** PASSED.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_028
**Test Description:** Negative counterpart of _008 (approve): three illegal approve targets, each rejected with its own code + a clear message (never silently succeed). All cases run (failures collected).
**Setup (precondition):** SA creates a partner; register a deal and approve it (status 'approved') so the illegal-transition case has a target.
**Test Steps:** (each case = one POST /v1/sa/deals/{id}/approve)
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → **404** Not Found, message "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Already-approved deal (illegal transition) → **400** 'cannot transition' (409 Conflict would be more precise, but 400 is accepted).
**Teardown:** delete the parent partner.
**Expected (overall):** Non-existent id → 404; malformed id → 400; illegal transition → 400/409. Never 5xx.
**Note:** PASSED — verified 2026-07-23. BE fixed the ghost-id gap (case 1): a well-formed non-existent id now returns **404** "not found" (was 400). All 3 cases pass. `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_029
**Test Description:** Negative counterpart of _009 (resolve-conflict): six invalid inputs, each rejected with its own code + a clear message. All cases run (failures collected).
**Setup (precondition):** SA creates a partner; register a deal (status 'registered', conflictStatus 'none' — a non-flagged target).
**Test Steps:** (each case = one POST /v1/sa/deals/{id}/resolve-conflict)
1. Invalid decision enum ('whatever') → **400** 'decision must be one of'.
2. Missing decision → **400** 'decision must be one of'.
3. Missing reasoning → **400** message mentions "reasoning".
4. Malformed id ('not-an-id') → **400** 'invalid id'.
5. Non-flagged deal (illegal state) → **400** message mentions "flagged" (409 Conflict would be more precise, but 400 is accepted).
6. Ghost id (well-formed but non-existent, 000000000000000000000000) → **404** Not Found, message "not found".
**Teardown:** delete the parent partner.
**Expected (overall):** Validation/format/state errors → 400; non-existent id → 404. Never 5xx.
**Note:** PASSED — verified 2026-07-23. BE fixed the ghost-id gap (case 6): a well-formed non-existent id now returns **404** "not found" (was 400). All 6 cases pass. `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_030
**Test Description:** Negative counterpart of _016 (extend-protection): eight invalid inputs, each rejected with its own code + a clear message. BE validates the body BEFORE the deal lookup, so field cases are self-proving on a ghost id (no real deal needed). All cases run (failures collected).
**Setup (precondition):** none — cases target a ghost/malformed id directly (body validation fires first; no sa-plans dependency).
**Test Steps:** (each case = one POST /v1/sa/deals/{id}/extend-protection)
1. Missing addedDays → **400** message "addeddays".
2. Missing reasoning → **400** message "reasoning".
3. addedDays = 0 → **400** "less than 1".
4. Negative addedDays → **400** "less than 1".
5. addedDays over max (181) → **400** "greater than 180".
6. Non-numeric addedDays ('abc') → **400** message "addeddays".
7. Malformed id ('not-an-id') → **400** "invalid id".
8. Ghost deal id (valid body, well-formed but non-existent) → **404** Not Found, message "not found".
**Expected (overall):** Body-validation / boundary / format / malformed → 400; non-existent id → 404. Never 5xx. Spec constraint: addedDays ∈ 1..180; reasoning required + non-empty.
**Note:** PASSED — verified 2026-07-23. BE fixed the ghost-id gap (case 8): a well-formed non-existent id now returns **404** "not found" (was 400). All 8 cases pass. `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_031
**Test Description:** Negative counterpart of _020 (get-by-id): two distinct rejection semantics — a malformed id is a bad request (400), a ghost id is a missing resource (404). Self-proving; GET → no idempotency concern. All cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/deals/{id}; expected code + message hint, never 5xx)
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → **404** Not Found, message mentions "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message mentions "invalid id".
**Expected (overall):** A malformed id → 400; a well-formed but non-existent id → 404. Never 5xx, no record returned.
**Note:** PASSED — verified 2026-07-23. BE fixed the ghost-id gap (case 1): a well-formed non-existent id now returns **404** "not found" (was 400, status contradicting the message). Both cases pass. This was the root-cause TC for the systemic ghost→404 gap. `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_032
**Test Description:** Negative counterpart of _019 (lose): three illegal lose targets, each rejected with its own code + a clear message (never 5xx). All cases run (failures collected).
**Setup (precondition):** SA creates a partner; register a deal (status 'registered', NOT approved — lose requires 'approved').
**Test Steps:** (each case = one POST /v1/sa/deals/{id}/lose)
1. Registered deal (illegal transition — not approved) → **400** 'cannot transition' (409 Conflict would be more precise, but 400 is accepted here).
2. Ghost id (well-formed but non-existent, 000000000000000000000000) → **404** Not Found, message "not found".
3. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
**Teardown:** delete the parent partner.
**Expected (overall):** Illegal transition → 400/409; malformed id → 400; non-existent id → 404. Never 5xx.
**Note:** PASSED — verified 2026-07-23. BE fixed the ghost-id gap (case 2): a well-formed non-existent id now returns **404** "not found" (was 400). All 3 cases pass. `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_033
**Test Description:** Idempotency counterpart of _016 (extend-protection): a repeat extension is ADDITIVE, not a no-op or a cap.
**Setup (precondition):** SA creates a partner; pick a plan; register a deal and capture its protectionExpiresAt (exp0).
**Test Steps:**
1. First extend (+30 days).
   → Expected: exp1 == exp0 + 30d.
2. Second extend (+30 days) — repeat behaviour.
   → Expected: HTTP 200; exp2 == exp1 + 30d (stacks from the current expiry); deal stays 'registered'.
3. Verify the total window persists (GET /v1/sa/deals/{id}).
   → Expected: persisted window == exp0 + 60d (2×addedDays).
**Teardown:** delete the parent partner.
**Expected (overall):** extend-protection is a parameterized mutating action — repeats are additive by design (not an idempotent no-op, not capped). Each call is also recorded in protectionExtensions[].
**Note:** PASSED. Probed per rule 8 (mutating action ≠ POST-create): behaviour is additive (exp0 +30 → +30 = +60). BE stamps each extension in protectionExtensions[] (extendedBy/at, previous/newExpiresAt, addedDays, trigger, reasoning).

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_034
**Test Description:** Negative counterpart of _018 (win): illegal transitions + bad ids are rejected with the correct code; the DTO's required intake fields should be enforced too. All cases run (failures collected).
**Setup (precondition):** SA creates a partner; a fresh approved deal is built per required-field case (a successful win consumes the deal).
**Test Steps:** (each case = one POST /v1/sa/deals/{id}/win)
1. Missing companyWebsite → expected **400** (required). **Currently FAILS** — BE returns 201 (won).
2. Missing industry → expected **400**. **Currently FAILS** — BE returns 201.
3. Missing adminFirstName → expected **400**. **Currently FAILS** — BE returns 201.
4. Missing adminLastName → expected **400**. **Currently FAILS** — BE returns 201.
5. Win a non-approved (registered) deal → **400** 'cannot transition'.
6. Ghost deal id (well-formed, absent) → **404** 'not found'. (Win correctly returns 404 here.)
7. Malformed deal id ('not-an-id') → **400** 'invalid id'.
8. Re-win an already-won deal → **400** 'cannot transition from won to won' (repeat rejected; mutating action, not a create).
**Teardown:** delete the parent partner.
**Expected (overall):** Missing required intake → 400; non-approved/already-won → 400; ghost id → 404; malformed id → 400.
**Note:** PASSED 2026-11-04 (TC 2060234). Since 2026-11-03 a win re-checks the deal's seat count against the plan: above its cap the BE answers 422 "This plan does not support overage — max 50 seats". The data factory drew 10–5000 seats, so the setup win of step 8 failed at random (and cases 1–4 could pass on that 422 instead of on the required-field check); it now draws 10–50. FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-020**). Gap (cases 1–4): WinDealDto declares companyWebsite/industry/adminFirstName/adminLastName as required, but the BE accepts a win with any/all missing (even an empty body → 201, deal won) — required-intake validation is not enforced. Cases 5–8 are correct (note: win returns 404 for a ghost id, unlike other SA endpoints). Confirm with BE.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_035
**Test Description:** SA lists deals: GET /sa-partners-api/v1/sa/deals returns the SA-wide deal list and every filter actually narrows it — partnerId, status, dealType and limit.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET the list with limit=5.
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; total an int > 0; at most 5 rows.
2. Filter by partnerId.
   → Expected: every row belongs to that partner, and the deal registered in setup is present.
3. Verify the deal row.
   → Expected: _id/partnerId/dealType/status/prospectName/createdAt present; status within the enum (registered|approved|in_progress|won|lost|expired|rejected); dealType within (referral|reseller|co_sell); no password/token/secret/credential key.
4. Filter by status.
   → Expected: every row carries that status.
5. Filter by dealType.
   → Expected: every row carries that type.
6. Compare limit=1 against limit=50.
   → Expected: exactly 1 row, and `total` unchanged — it counts the result set, not the page.
**Teardown:** none — the registered deal stays on the shared partner.
**Expected (overall):** the SA deal list is well-formed and every filter narrows the result.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Written against a specific failure mode: a filter that is accepted and then ignored. BUG-API-023 is exactly that on `/directory/users/{userId}/deals`, so each filter here is asserted to narrow rather than merely to return 200.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_036
**Test Description:** Negative counterpart of _035: values outside an enum, a malformed id, bad pagination, and a well-formed id that matches nothing.
**Setup (precondition):** None — read-only.
**Test Steps:**
1. status='bogus', then dealType='bogus'.
   → Expected: HTTP 400 on both, each body listing every allowed value.
2. partnerId='not-an-id'.
   → Expected: HTTP 400.
3. limit=-1, limit=0, page='abc'.
   → Expected: HTTP 400 on all three — a nonsensical page size is refused, never resolved to unbounded.
4. partnerId=<ghost, well-formed>.
   → Expected: HTTP 200 with total=0 — an empty result is not an error.
**Teardown:** none.
**Expected (overall):** every invalid filter is refused with a 4xx that names the problem, and an empty result is distinguished from an error.
**Note:** FAILED by design at step 3 — **BUG-API-025**. `limit=-1` IS refused with 400, so the guard exists; `limit=0` and `page='abc'` slip past it and the endpoint answers 200 with **all 1406 rows in one page**. The impact is a full-table dump per request rather than a mere validation gap. Steps 1, 2 and 4 all pass. Worth checking whether other list endpoints share the same guard.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_037
**Test Description:** SA remediation POST /sa-partners-api/v1/sa/deals/{id}/link-tenant, walked guard by guard. Each case sends a payload valid in every other respect, so the refusal can only come from the guard under test.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. Link a deal that is still `registered`.
   -> Expected: 4xx — only a won deal has a tenant to link.
2. Link the WON deal to a tenantId that does not exist.
   -> Expected: 4xx naming the unknown tenant.
3. Link with tenantId = the platform tenant `blazeup-platform`, then with a 9-character reason.
   -> Expected: HTTP 400 on both — the DTO carries @NotEquals(PLATFORM_TENANT_ID) and requires a 10-500 char reason.
4. Link with goLiveAt in the future, before `closedAt`, and not a date at all.
   -> Expected: HTTP 400 each time — goLiveAt is the commission-eligibility anchor.
5. Link using a ghost deal id, then a malformed one.
   -> Expected: 4xx on both, never 5xx.
6. Re-read the WON deal.
   -> Expected: `wonTenantId` and `provisioningState` are exactly what they were right after the win (the baseline captured at setup) — no refused call moved them.
**Teardown:** none — the two deals (one WON, which provisions a real tenant attributed to the Referral partner) stay.
**Expected (overall):** every invalid link is refused and none of them writes anything.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED (2026-10-20, run_20261020_163754) after two test-side fixes, both forced by provisioning starting to WORK on staging that day. (1) Step 6 used to assert the won deal had no `wonTenantId` and was still `awaited` — a premise from when provisioning was stuck. The win now provisions the tenant itself, inside the `/win` call: run_20261020_160508 created tenant 000371 "QA-AUTO LinkTenant Co" (this TC's companyName) at 16:07:37, BEFORE `/win` returned and before the first link attempt, so the failure there was the test, not a guard that wrote. Step 6 now compares against a baseline read right after the win. (2) The win intake sent a FIXED `adminEmail`; with real provisioning a repeated admin email is refused 409 "[EMAIL_CONFLICT] The admin email is already used by another tenant", so it is now unique per run. Earlier history: FAILED at setup through 2026-10 on BUG-API-043 (now CLOSED); before 2026-10-14 the setup also hand-built a dotted tenantDomain. NEGATIVE-ONLY by necessity: a successful link needs a real, unclaimed, provisioned tenant, which automation must not borrow (Guard 7). Step 6 is the one the others cannot cover — a guard that returns an error but writes anyway is worse than no guard.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_038
**Test Description:** The point of PR #148. Before it, `currency` was accepted and discarded, so every `estimatedAcvCents` was read as US dollars — a VND 2.4bn deal counted as $2.4bn and pushed the partner to the top tier. BUG-API-051 then found the opposite: the client's currency was stored instead of the plan's. Since the contract change deployed 2026-10-20 the PLAN decides: a catalog-plan deal is registered with no `currency` at all and takes the plan's, and a `currency` sent alongside a `planId` is refused outright — whether it matches the plan or not — so the client can no longer override the plan either way. Checked on the create response, by id and in the list, because a value that is correct on create but wrong on read is just as broken for the UI. All cases run and failures are collected.
**Setup (precondition):** An active seeded partner + a published billing plan + that plan's currency.
**Test Steps:**
1. Setup: an active partner + a published plan + its currency.
   → Expected: the partner is ACTIVE so deals can be registered against it; the plan's currency is known (e.g. `INR`).
2. A deal on a catalog plan is stored in the PLAN's currency.
   → Expected: registering with a `planId` and NO `currency` stores the plan's code (e.g. `INR`) on the 201 body.
3. A currency sent with a catalog plan is refused, matching or not.
   → Expected: sending the plan's own code, the same code lower-cased + padded, and each other code of USD / VND / INR — each alongside the `planId` — is refused 400 "An existing plan already sets the billing cycle and currency".
4. The same code is there when the deal is read back.
   → Expected: `GET /v1/sa/deals/{id}` returns the plan's currency.
5. The list surface carries it too.
   → Expected: the deal appears in the deal list with the plan's currency — list and detail never disagree.
**Teardown:** `created_resources` marks each deal lost; the seeded partner is deleted by its fixture.
**Expected (overall):** A catalog-plan deal is stored in its plan's currency and the client cannot override it.
**Note (PASSED — BUG-API-051 CLOSED, 2026-10-20 run_20261020_162615):** All five steps PASS on the new contract: the deal took `INR` from the plan with no currency sent, and every client-sent currency alongside the `planId` was refused 400. BUG-API-051 (client's currency stored instead of the plan's) no longer reproduces — triage reports it RESOLVED; BUG-API-051 has since been CLOSED in the tracker and the `be_gap` marker removed. History: PASSED 2026-10-15 as "stored = sent, normalised"; rewritten earlier on 2026-10-20 to expect the plan's currency (FAILED, BUG-API-051); re-scoped the same day after the BE started REFUSING a client currency with a catalog plan instead of ignoring it.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_039
**Test Description:** Negative counterpart of _038 — regression guard for TWO separate defects, both fixed 2026-11-02 (PR #205). A code that is not exactly three letters is not refused: the BE answers 201 and stores the deal with NO currency at all (**BUG-API-048**). And a code that IS three letters is taken at face value, so `ABC` becomes a currency (**BUG-API-049**) even though `CreateDealDto` documents the field as ISO 4217. Either way an amount ends up without a usable unit — the same class of defect PR #148 was written to fix. Two facts here ARE correct and are asserted as such: the key is ABSENT rather than null (so the UI can tell "unknown" from a real value), and an empty string is properly refused 400. All cases run and failures are collected.
**Setup (precondition):** An active seeded partner + one plan module, so each deal is registered on a CUSTOM plan (`isCustomPlan: true`, inline plan). Since 2026-10-20 that is the only path that still accepts a `currency` — on a catalog plan every code is refused because the plan owns the currency, which would make this TC pass for the wrong reason.
**Test Steps:**
1. Setup: an active partner + a plan module (custom plan).
   → Expected: the partner is ACTIVE and a module is picked from `GET /sa-plans-api/v1/billing-plans/plan-modules`.
2. A malformed code must not be accepted.
   → Expected: `US`, `usd1`, `$`, `U$D`, `USDD` are each refused with 400, never silently dropped.
3. Three letters is not the same as a real currency.
   → Expected: `ABC`, `XYZ`, `QQQ` are each refused with 400 — `CreateDealDto` documents the field as ISO 4217, so a shape check alone is not the contract.
4. When dropped, the key is ABSENT, never null.
   → Expected: if the BE still drops the code, `currency` is missing from the body entirely — a null would be formatted as a currency by any truthiness check.
5. An empty currency is refused outright.
   → Expected: `currency: ""` answers 400 — it is a required field of `CreateDealDto`.
**Teardown:** `created_resources` marks each created deal lost; the seeded partner is deleted by its fixture.
**Expected (overall):** Every invalid currency code is refused rather than silently dropped or taken at face value.
**Note (PASSED 2026-11-02, run_20261102_130335 — BUG-API-048 + BUG-API-049 FIXED by PR #205, both CLOSED):** on a custom plan all nine invalid codes (`US`, `usd1`, `$`, `U$D`, `USDD`, `ABC`, `XYZ`, `QQQ`, `""`) answer 400 "currency must be a valid ISO 4217 currency code (for example USD)". Valid codes still pass (probe 2026-11-02, custom plan): `USD` → USD, `" usd "` → USD, `vnd` → VND, `INR` → INR, all 201 — so the fix is not a blanket refusal. Step 4 now takes its "BE refuses 'US'" branch: there is no drop path left. History: FAILED by design 2026-10-16 → 2026-10-20 (five malformed codes stored with no currency = 048; `ABC` stored as a currency = 049). `be_gap` marker removed.

#### PARTNER_API_DEAL_REGISTRATION_PIPELINE_040
**Test Description:** The currency decides what every amount on the deal MEANS, so letting it change later would silently re-denominate a signed contract — the same confusion PR #148 set out to end. `UpdateDealDto` therefore has no `currency` field at all: a body carrying only that is refused "No editable fields provided", and the stored code must be untouched afterwards. Proving the value did not move matters more than the status code — a request can be refused and still have written something.
**Setup (precondition):** An active seeded partner + a deal registered in its plan's currency (e.g. `INR`).
**Test Steps:**
1. Setup: a deal registered in its plan's currency.
   → Expected: the deal is stored with the plan's currency; a different code from USD / VND / INR is picked for the PATCH attempts.
2. A body of only `currency` is refused.
   → Expected: `PATCH {currency: "<other>"}` and its lower-cased form each answer 4xx (measured: 400 "No editable fields provided"), never 2xx and never 5xx.
3. The stored currency is unchanged.
   → Expected: reading the deal back still shows the plan's currency.
4. Currency does not ride along with an editable field.
   → Expected: a PATCH carrying a valid editable field alongside `currency` leaves the stored code at the plan's currency — the unrecognised field is stripped, not applied.
**Teardown:** `created_resources` marks the deal lost; the seeded partner is deleted by its fixture.
**Expected (overall):** The deal currency cannot be changed after registration.
**Note:** PASSED (2026-10-20, plan INR, PATCH tried USD / usd → 400; mixed PATCH 200 with currency still INR). Until 2026-10-20 the setup registered a hardcoded USD deal regardless of the plan; it now registers on the catalog plan with NO `currency` in the payload, so the plan decides it (the 2026-10-20 contract — see _038). Re-run PASSED 2026-10-20 (run_20261020_162615). Step 4 is the one the status code alone cannot cover: a refusal that still writes is worse than no refusal.

### API · DEAL_APPROVAL_QUEUE

#### PARTNER_API_DEAL_APPROVAL_QUEUE_001
**Test Description:** SA rejects a queued (registered) deal from the approval queue (POST /v1/sa/deals/{id}/reject, body reviewNotes).
**Setup (precondition):** SA creates a partner; pick a plan; register a deal (status 'registered' = queued for review).
**Test Steps:**
1. Reject the deal with a reason (reviewNotes).
   → Expected: accepted (HTTP 201, envelope statusCode 200); status becomes 'rejected'.
2. Verify the rejection persists (GET /v1/sa/deals/{id}).
   → Expected: fetched deal status still 'rejected'.
**Teardown:** delete the parent partner.
**Expected (overall):** A registered deal is rejected and stays rejected.
**Note:** PASSED. Negative/illegal-state counterpart is _011.

#### PARTNER_API_DEAL_APPROVAL_QUEUE_011
**Test Description:** Negative counterpart of _001 (reject): three illegal reject targets, each rejected with its own code + a clear message. All cases run (failures collected).
**Setup (precondition):** SA creates a partner; register a deal and reject it (status 'rejected') so the illegal-transition case has a target.
**Test Steps:** (each case = one POST /v1/sa/deals/{id}/reject)
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → **404** Not Found, message "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Already-rejected deal (illegal transition) → **400** 'cannot transition' (409 Conflict would be more precise, but 400 is accepted).
**Teardown:** delete the parent partner.
**Expected (overall):** Non-existent id → 404; malformed id → 400; illegal transition → 400/409. Never 5xx.
**Note:** PASSED — verified 2026-07-23. BE fixed the ghost-id gap (case 1): a well-formed non-existent id now returns **404** "not found" (was 400). All 3 cases pass. `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_DEAL_APPROVAL_QUEUE_012
**Test Description:** SA approval settings (`/v1/sa/approval-settings`) — the platform-wide approval-chain defaults: read them, refuse a bad PUT without changing anything, store a valid change, and a partner created afterwards carries the new default chain.
**Setup (precondition):** SA token; the SA user id and the QA approver (ADMIN2) id are known (else BLOCKED). The settings are GLOBAL: snapshot `GET /v1/sa/approval-settings`. Only the partner rule is changed; `requiredApprovers` is never set to 0.
**Test Steps:**
1. GET the settings.
   → Expected: partner / deal / commission each have `requiredApprovers` in 0..10 and as many `defaultApprovers`; `deal` carries `conflictResolver` and `markWonApprover`.
2. PUT partner = {requiredApprovers 2, defaultApprovers [1 id]}.
   → Expected: HTTP 400; the partner rule unchanged.
3. PUT partner = {requiredApprovers 11, …}.
   → Expected: HTTP 400; the partner rule unchanged.
4. PUT partner = {requiredApprovers 1, defaultApprovers [another SA user]}.
   → Expected: 200/201; GET shows the new approver; deal and commission rules untouched; `updatedBy` = the caller.
5. Create a partner (not approved — no chain pinned by automation).
   → Expected: its `approvalChain` approvers = [the new default].
**Teardown:** the snapshot is PUT back (finally); the partner is deleted by the `seeded_partner` fixture.
**Expected (overall):** invalid settings are refused atomically; a valid change is stored and applied to new records.
**Note:** FAILED 2026-11-26 (run_20261126_124652, same on run_20261126_145928) at step 5 — **BUG-API-069**: the settings are stored (steps 1–4 pass), but the partner created next carries `approvalChain: []` and `requiredApprovers: 0`. PASSED 2026-11-16 and 2026-11-06 (TC 2061112, run_20261106_221900).

### API · DEAL_COLLABORATION

#### PARTNER_API_DEAL_COLLABORATION_001
**Note (BLOCKED):** PRD §4.5 / §8.5 specifies a per-deal **SHARED NOTES thread** — partner (on stgpartners) and the BlazeUp SA rep (on stgsa) both add notes to the SAME deal, each note recording the author (actor) + timestamp, append-only (see the §4.5 "SHARED NOTES" mock: "Jamie Walsh 1 May …" / "Sarah Chen 2 May …"). PRD §8.5 puts the write on the partner side: `PATCH /v1/partner/deals/:id (notes, docs)`. NOT built on staging: (a) the partner-portal deal is **GET-only** (`GET /v1/partner/portal/deals/{id}` — no PATCH), so a partner cannot add a note; (b) the SA side (`PATCH /v1/sa/deals/{id}`) only **overwrites one flat `notes` string** — no per-note actor/timestamp, no append, no shared thread. So the shared-notes collaboration feature does not exist yet. Do NOT re-scope to "SA overwrites a flat notes string" and call it collaboration (that is a different, lesser feature and would misrepresent the test). Unblock when BE ships the shared-notes thread (actor + timestamp, append, partner + SA writers).

#### PARTNER_API_DEAL_COLLABORATION_002
**Note (BLOCKED):** PRD §4.5 shows a per-deal **DOCUMENTS** area ("[Upload]" + a document list) and §8.5 folds it into `PATCH /v1/partner/deals/:id (notes, docs)`. NOT built on staging: the partner-portal deal is GET-only, the SA `UpdateDealDto` has no `documents` field, and PATCH with a `documents` payload is rejected ("No editable fields provided") — there is no endpoint to upload, list, or download deal documents. Unblock when BE exposes a deal-documents surface.

### API · PIPELINE_MANAGEMENT

#### PARTNER_API_PIPELINE_MANAGEMENT_001
**Test Description:** A partner lists its deals (GET /partner/portal/deals) — only its OWN deals are returned (scoped).
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET the partner's own deals list (GET /partner/portal/deals?limit=20).
   → Expected: HTTP 200; `data` is a non-empty list.
2. Verify the registered deal appears AND the list is scoped to the caller.
   → Expected: the registered deal id is in the list AND every row's partnerId == the caller's partner (no cross-partner leakage).
**Teardown:** none — the registered deal stays on the shared partner.
**Expected (overall):** The own-deals list is correctly scoped to the authenticated partner.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Negative (invalid filter/pagination) counterpart is _011.

#### PARTNER_API_PIPELINE_MANAGEMENT_002
**Test Description:** A partner filters its deals list by status (GET /partner/portal/deals?status=registered).
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. Filter the own-deals list by status=registered (GET /partner/portal/deals?limit=20&status=registered).
   → Expected: HTTP 200; non-empty; every returned deal has status 'registered' AND the freshly-registered deal is included.
**Teardown:** none — the registered deal stays on the shared partner.
**Expected (overall):** The status filter is applied correctly.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Valid deal-status enum: registered, approved, in_progress, won, lost, expired, rejected.

#### PARTNER_API_PIPELINE_MANAGEMENT_011
**Test Description:** Negative counterpart of _001/_002: an invalid filter / oversized pagination is validated by the BE and rejected with 4xx + a clear message (never 5xx). All cases run (failures collected).
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:** (each case = one GET /partner/portal/deals with an invalid query)
1. status=bogus (out-of-enum) → **400**, message mentions "status".
2. limit=999999 (over max) → **400**, message mentions "limit".
**Teardown:** none — the shared account is only read.
**Expected (overall):** Invalid filter/pagination is rejected (4xx), never 5xx.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. BE validates both (returns 400) — not lenient.
#### PARTNER_API_PIPELINE_MANAGEMENT_012
**Test Description:** SA reads deal-pipeline KPIs across every partner (GET /sa-partners-api/v1/sa/deals/stats) — the SA-wide twin of DASHBOARD_DATA_002, with the provisioning-watchdog block that belongs only here.
**Setup (precondition):** None for steps 1-3 (read-only). Step 4 registers one more deal on the fixed Referral partner.
**Test Steps:**
1. GET the SA aggregate.
   -> Expected: HTTP 200; the same scalars and buckets as the portal twin, all `int` and >= 0; total > 0 (staging holds well over a thousand deals).
2. Check `byProvisioningState`.
   -> Expected: PRESENT here, carrying all four states (awaited|overdue|resolved|legacy_unknown), each an int >= 0. This is the only surface allowed to expose it.
3. Cross-check against GET /v1/sa/deals.
   -> Expected: stats total = list total = sum(byStatus).
4. The Referral partner registers one deal and reads its own stats.
   -> Expected: the deal is created.
5. GET the aggregate filtered by that partnerId, then by a ghost partnerId.
   -> Expected: for the real partner, total = the partner's own total (and below the platform total) and byStatus[<status>] = its own bucket; total = 0 for the ghost.
**Teardown:** none — the registered deal stays on the shared partner.
**Expected (overall):** the SA aggregate is platform-wide, carries the watchdog block, agrees with the list, and narrows on partnerId.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Measured 2026-09-24: total 1412, byProvisioningState {awaited 0, overdue 81, resolved 0, legacy_unknown 0}. Step 3 is the assertion worth the most — two views of one collection disagreeing means the stats match stage has drifted from the list query, which nothing else would catch. Step 5 guards the BUG-API-023 failure mode: an SA figure that accepted `partnerId` and ignored it would report platform-wide numbers on a single partner's page. NOTE: the requirement row for this endpoint is §5.5 SA Analytics, but its TCs live in the PIPELINE_MANAGEMENT registry section — requirement taxonomy and test-registry taxonomy differ here by design.

#### PARTNER_API_PIPELINE_MANAGEMENT_013
**Test Description:** Negative counterpart of _012: every enum filter, a malformed id, and a well-formed id that matches nothing.
**Setup (precondition):** None — read-only.
**Test Steps:**
1. Filter by status, dealType, conflictStatus and provisioningState, each set to 'bogus'.
   -> Expected: HTTP 400 each time, and each body lists that filter's allowed values.
2. Filter with partnerId='not-an-id'.
   -> Expected: HTTP 400.
3. Filter with a ghost partnerId.
   -> Expected: HTTP 200, total = 0, and byStatus/byType/byProvisioningState all still present.
**Teardown:** none.
**Expected (overall):** every invalid filter is refused and an empty match stays fully zero-filled.
**Note:** PASSED. Step 3's bucket check is deliberate: zero-filling has to survive an empty match, or an SA dashboard filtered to a quiet partner renders blanks where it should render zeros.

### API · TENANT_PROVISIONING_ATTRIBUTION

> Note: this section's TC ids group several features (close→provision→commission→attribution). Per the user's decision the grouping is kept as-is for now; some rows really belong to co-sell / commissions / CRM.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_001
**Note (BLOCKED):** Co-sell split accept/lock endpoint POST /v1/partner/deals/:id/cosell-split-accept not in dev build. (Mis-grouped — really a co-sell case.) Unblock when BE ships it.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_002
**Test Description:** Provision leg of the close→provision→commission chain (PRD v1.8 §7.1). Registers, approves and WINS a referral deal, then asserts the win actually provisions a tenant: `wonTenantId` + `goLiveAt` stamped and `provisioningState='resolved'` within a bounded poll. `goLiveAt` anchors the commission eligibility window, so this is the gate every downstream commission step depends on.
**Setup (precondition):** A fresh seeded partner + a published billing plan; a referral deal registered and approved (status 'approved'). The approve/win path is runnable via API (approve supplies a catalog plan `_id`; win supplies the required `adminPhoneNumber`). **Win intake uses REAL data (2026-10-02):** the tenant admin is a real mailbox from `.env` (`PROVISION_ADMIN_EMAIL`/`_FIRST_NAME`/`_LAST_NAME`/`_PHONE`/`_COUNTRY`; COUNTRY is ISO alpha-2, default `VN`, and drives the tenant `country`, the admin phone `countryCode` and the prospect country together — BE validates `countryCode` as alpha-2, not a dial code), plus-addressed per run (`you+prov-<id>@company.com`) — provisioning mails the new tenant's login/confirmation there; `tenantDomain` is a bare label `qa-auto-prov-<id>` (no dots — the domain rule). SKIPPED (opt-in, not BLOCKED — so CI stays green) while `PROVISION_ADMIN_EMAIL` is unset.
**Test Steps:**
1. Mark the approved deal as won (win intake incl. the required `adminPhoneNumber{number,countryCode}`).
   → Expected: HTTP 201; status='won'; body message confirms provisioning kicked off.
2. Poll the deal (≤90s, every 10s) until provisioning completes.
   → Expected: within the window, `wonTenantId` and `goLiveAt` are both set on the deal.
3. The WON deal has `wonTenantId` + `goLiveAt` stamped.
   → Expected: `wonTenantId` non-empty (tenant provisioned) and `goLiveAt` set (commission-window anchor).
4. `provisioningState` reached 'resolved'.
   → Expected: `provisioningState='resolved'` (not 'awaited'/'overdue') — the deal is no longer awaiting provisioning.
**Teardown:** none, deliberately — pass OR fail (agreed with BE 2026-10-02). A won deal is handed to another team's provisioning service asynchronously; deleting the partner mid-flight cuts that flow and leaves nothing for the PO to check. The run log prints `KEPT for provisioning follow-up: partner=… deal=… tenantDomain=… adminEmail=…`. (Until 2026-10-02 the code deleted the partner at teardown, contradicting this line.)
**Expected (overall):** winning an approved deal drives the async provision chain to completion — the tenant is provisioned and the commission eligibility window can begin.
**Note (FAILS — reproduces BUG-API-033):** Scope is the provision leg ONLY; the commission/accrual leg stays blocked on _005/_006 (needs `COMMISSION_ACCRUAL_ENABLED=true` + a `payment.gateway.payment.succeeded` event). Currently FAILS by design: on staging no won deal reaches 'resolved' (byProvisioningState.resolved=0, overdue=117, won=262 as of 2026-10-01); `wonTenantId`/`goLiveAt` never stamped. §7.1 is marked BE=Done but the provisioning worker appears not to run on staging — raised at Khoa's request as BUG-API-033. Turns PASS once provisioning completes, making it the §7.1 regression guard.
**Note:** FAILED 2026-11-03 (TC 2061602) — **BUG-API-060** (Open, logged 2026-11-04): the deal stays provisioningState='awaited' with no goLiveAt for ~28 min after the win (deal 6ae9c2af…: goLiveAt 11:17:17Z, provisioningResolvedAt 11:45:15Z), past the 90 s poll.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_003
**Note (BLOCKED):** Depends on win/close + downstream billing/invoice ("reseller close → invoice targets the reseller"). Unblock when win + billing verification are available.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_004
**Note (BLOCKED):** Depends on win/close + a pre-provisioned tenant + billing line-items downstream. Unblock when expansion-close + billing verification are exposed.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_005
**COVERED (2026-11-17) by PARTNER_API_COMMISSIONS_PAYOUTS_025 step 2 (accrued commission = the deal-stamped rate × the payment; v1 has no NN/EN bands) — no separate TC.**
**Note (SUPERSEDED by v1 — REWRITE):** Original intent "expansion NN → full rate" tested the NN/EN/EE lifecycle **band** rate. **v1 SHIPPED dropped bands entirely** (LLD `commission-recurring-accrual` §13): there is a single **flat, deal-stamped rate** applied to the full payment, gated only by a binary eligibility window (`goLiveAt + COMMISSION_ELIGIBILITY_WINDOW_MONTHS`, default 12mo, exclusive). No NN band exists to assert. → Re-scope to: "an accrued commission on an in-window payment uses the deal-stamped `commissionRate` (flat, not a lifecycle band)". **Unblock:** commission now accrues from `payment.gateway.payment.succeeded` (NOT deal-win) — needs `COMMISSION_ACCRUAL_ENABLED=true` on staging + a WON referral/co-sell deal with `goLiveAt` + a way to emit a payment-succeeded event.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_006
**Test Description:** Re-scoped 2026-11-30 (v1 has no NN/EN/EE rate bands — LLD `commission-recurring-accrual` §13): every in-window payment on a won Referral client accrues its OWN `ACCRUED` commission row (billing cadence → N rows, §7.1), each at the ONE flat rate stamped on the deal at approval. Two payments with different invoices and amounts → two rows, same rate, each gross = rate × its own payment; the first row is not touched by the second payment.
**Setup (precondition):** An EXISTING won Referral deal of the fixed Referral partner (fixture `won_referral_deal`: provisioning resolved, rate stamped, won ≥ 24 h, inside the 12-month window, the only won deal of its tenant) — BLOCKED when none fits or `SA_INTERNAL_API_KEY` is missing. The payment trigger is `POST /v1/sa/admin/test-payment-event` (internal x-api-key).
**Test Steps:**
1. Simulate a 1,200 USD payment (invoice 1) on the won client.
   → Expected: 200.
2. Read the deal's commissions for invoice 1.
   → Expected: exactly 1 row, `status` accrued, `rate` = the deal-stamped rate, `basisCents` 1200, `grossAmountCents` = rate × 1200.
3. Simulate an 800 USD payment (invoice 2, new) on the same client.
   → Expected: 200.
4. Read the deal's commissions for invoice 2.
   → Expected: exactly 1 NEW row (`_id` ≠ the 1st), `status` accrued, `rate` = the 1st row's rate, `basisCents` 800, `grossAmountCents` = rate × 800, same `dealId` / `partnerId` / `currency`; no password/token/secret field.
5. Read invoice 1's row again.
   → Expected: still 1 row, `_id` / `status` / `rate` / `basisCents` / `grossAmountCents` unchanged.
**Teardown:** none — both rows stay ACCRUED on the shared deal (as _025's control row).
**Expected (overall):** each in-window payment accrues a separate commission at the same flat deal-stamped rate; no lifecycle band changes the rate.
**Note:** PASS 2026-11-30 (TC 2061606, run_20261130_132656; deal `6b07c8b1547ad32ea14c9879` → tenant 000461, rate 0.12: 1,200 → 144, 800 → 96). Negatives (same invoice again, outside the window, tenant with no won deal) and the repeat-invoice idempotency are COMMISSIONS_PAYOUTS_025 steps 3–4 — not repeated here. Original intent ("expansion EN → lower rate") tested a lifecycle band that v1 dropped.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_007
**Note (BLOCKED):** Depends on the deal-win flow (DEAL_018, deferred) + a downstream CRM connector to verify "deal won → CRM closes won with tenant id". Unblock when win is safely runnable.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_008
**Test Description:** A provisioned tenant carries its partner, permanently: the tenant record names the partner, the attribution ledger holds the client with the deal that won it, and deal, tenant and attribution agree on the partner.
**Setup (precondition):** The newest WON deal of the fixed Referral partner whose tenant is provisioned (`provisioningState` resolved, `wonTenantId` set) — BLOCKED when there is none. Read-only.
**Test Steps:**
1. GET /sa-tenants-api/tenants?search=<tenant id>.
   → Expected: the tenant's `partner` block = the partner's `_id`, `name`, `code`.
2. GET /v1/sa/partner-attributions?clientTenantId=<tenant id>.
   → Expected: a row for the winning deal (`dealId`), with `source`, `billingModel`, `attachedAt`, `goLiveAt`, `status` set and an `attributionHistory` list.
3. Compare deal, tenant and attribution.
   → Expected: the same `partnerId`; the attribution's `goLiveAt` = the deal's.
**Teardown:** none — read only.
**Expected (overall):** the partner is written onto the tenant and its attribution when the tenant is provisioned.
**Note:** PASS 2026-11-17 (TC 2061608; tenant of deal 6afaa05b…, Nhaccuatui PAR-324459, source partner_referral, billing direct). Was BLOCKED until a won deal's tenant could be provisioned on staging (provisioning runs since 2026-10-20; ~20–70 min per win, BUG-API-060).

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_009
**Note (BLOCKED):** No exposed API for an SA tenant-attribution override with two-eye (dual) approval + history. Unblock when BE exposes the attribution-override endpoint.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_010
**Note (BLOCKED):** Co-sell split lock-after-accept endpoint POST /v1/partner/deals/:id/cosell-split-accept not in dev build. Same endpoint as _001. Unblock when BE ships it.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_011
**COVERED (2026-11-17) by PARTNER_API_DEAL_REGISTRATION_PIPELINE_021 (its bad expectedCloseDate case) — no separate TC.**
**Note (NOT_STARTED — redundant / cross-ref):** "Validate invalid expectedCloseDate → 400" is already exercised by **DEAL_REGISTRATION_PIPELINE_021** (its bad-date case: `expectedCloseDate` not ISO-8601 → 400, and missing expectedCloseDate → 400). _021 currently PASSES, so this validation is covered. NOT blocked — there is simply no distinct assertion to add if built standalone. Do NOT build a duplicate; treat as covered by _021. (If a standalone line is ever needed, point it at the same POST /v1/sa/deals date validation.)

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_012
**Test Description:** SA reads the tenant↔partner attribution ledger (GET /sa-partners-api/v1/sa/partner-attributions) and one row by id. Asserts the envelope, the row schema, that the `partnerId` and `status` filters actually narrow, that the detail route returns the row asked for, and — the load-bearing one — that the SA view spans MORE THAN ONE partner, which is the exact opposite of the partner-portal twin.
**Setup (precondition):** The ledger holds at least one row. Automation cannot create an attribution (it is written only once a won deal's tenant is provisioned), so rows are read, never seeded; every id is discovered at run time and nothing is written.
**Test Steps:**
1. GET the ledger with limit=50.
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; at least one row — an empty ledger fails the precondition loudly rather than passing on an empty set.
2. Check every row.
   → Expected: each carries _id/partnerId/partnerName/clientTenantId/status/clientLifecycleState/source/arrCents/currency/attachedAt; `status` within (active|terminated); `clientLifecycleState` within (active|suspended|churned); `arrCents` an int; no password/token/secret/credential key.
3. Count the distinct `partnerId` on the page.
   → Expected: more than one — the SA ledger must not be partner-scoped; that scoping belongs to the portal route.
4. Filter by the `partnerId` of the first row.
   → Expected: a non-empty result, every row carrying that partnerId, and a `total` lower than the unfiltered one.
5. Filter by that row's `status`.
   → Expected: only rows with that status.
6. GET /partner-attributions/{id} for the first row.
   → Expected: the SAME _id and partnerId as the list row — not merely any row.
**Teardown:** none — read-only.
**Expected (overall):** the SA ledger is SA-wide, its filters narrow rather than being accepted and ignored, and the detail route is exact.
**Note:** PASSED. Measured 2026-09-23: total=10 across **6 distinct partners**; the partnerId filter narrowed 10 → 1; the detail route returned the requested row. Step 3 is the load-bearing assertion and pairs with CLIENT_HEALTH_MSP_010 step 4 — together they pin both halves of the scope boundary: SA reads every partner's row here, a partner reading a foreign row there gets the same "not found" as for an id that does not exist. Step 4 is written against the BUG-API-023 failure mode (a filter accepted then ignored); it does not occur here.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_013
**Test Description:** Negative counterpart of _012: values outside an enum, a malformed id on both the filter and the path, a well-formed id that matches nothing, and nonsensical pagination.
**Setup (precondition):** None — read-only.
**Test Steps:**
1. Filter with status='bogus', then clientLifecycleState='bogus'.
   → Expected: HTTP 400 on both, each body listing every allowed value.
2. Filter with partnerId='not-an-id'; GET /partner-attributions/not-an-id.
   → Expected: HTTP 400 on both.
3. Filter with a ghost partnerId; GET /partner-attributions/{ghost id}.
   → Expected: the filter answers 200 with total = 0 (no match is not an error); the detail route refuses with a 4xx, never 200 and never 5xx.
4. GET the ledger with limit=-1, limit=0, page='abc'.
   → Expected: HTTP 400 on all three.
**Teardown:** none — read-only.
**Expected (overall):** every invalid filter and id is refused, and an empty result is distinguished from an error.
**Note (FAILED — by design, BUG-API-028):** Steps 1–3 pass in full. Step 4 fails — `limit=-1` is correctly refused with 400 ("Invalid pagination: limit must be a positive integer"), but `limit=0` and `page='abc'` both answer 200 with the entire 10-row ledger. Unlike the portal twin this list is NOT empty, so a caller really does receive the whole SA-wide ledger in one page. This is the **fourth** endpoint with the identical root cause after BUG-API-025 (/v1/sa/deals), BUG-API-026 (/portal/modules) and BUG-API-027 (/portal/clients) — every one of them refuses `limit=-1` and accepts `limit=0`/`page=abc`, which points at one shared pagination validator rather than four separate misses. Recommend one fix at that layer closing all four. Confirm with BE.

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_014
**Test Description:** Transfer an ACTIVE attribution (a client tenant) to another partner (`POST /v1/sa/partner-attributions/{id}/transfer`): the two-eye rule, a too-short reason and the partner it already has are refused and change nothing; a valid transfer moves the client, records the history and re-syncs the client relationships.
**Setup (precondition):** SA token; SA user id and QA approver id known (else BLOCKED). Two throwaway ACTIVE partners A and B. A free ACTIVE staging tenant (no attribution yet; discovered, never hard-coded — none → BLOCKED) attached to A via `assign-tenant` (referral), so no existing attribution is touched.
**Test Steps:**
1. Transfer to B with `approvedBy` = the caller.
   → Expected: 4xx; still partner A.
2. Transfer to B with a 9-character reason.
   → Expected: 400; still partner A.
3. Transfer to A (the partner it already has).
   → Expected: 400.
4. Valid transfer to B (reason ≥ 10 chars, `approvedBy` = QA approver).
   → Expected: 200/201; `partnerId` = B; status active; `dealId` dropped; `attributionHistory` ends with B, after A.
5. List client relationships of the tenant (`GET /v1/sa/partner-client-relationships?clientTenantId=…`).
   → Expected: A's relationship `ended` with `endReason = attribution_transferred`; B's `active`.
**Teardown:** the attribution is terminated (while its partner is ACTIVE); both partners deleted.
**Expected (overall):** a transfer needs a second person, a real reason and a different partner; when valid it moves the client and its relationships.
**Note:** FAILED 2026-11-06 (TC 2061614, run_20261106_213825): steps 1–4 pass (403 / 400 / 400 / 201 with history). Step 5: the tenant has no relationship rows at all (A and B both `None`). Same cause as _015: `partner-client-relationships` is empty on staging for every partner and tenant probed. Covered by BUG-API-067 (logged on _015, `ALSO FAILS: TC-2061614`); cause to confirm with BE (relationship writer / backfill deployed on staging?).

#### PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_015
**Test Description:** List client relationships (`GET /v1/sa/partner-client-relationships`) of a partner / of a client tenant; a list with neither filter, a page over 100 or a malformed id is refused; a ghost partner lists nothing.
**Setup (precondition):** The fixed Referral partner (`test_members.referral.partner_id`, else BLOCKED) and one of its ACTIVE clients from the attribution ledger. Read-only.
**Test Steps:**
1. By `partnerId`.
   → Expected: ≥ 1 row (the partner has active clients); every row of that partner; `relationshipType` in reseller_of_record / implementation / referral; `status` in pending / active / ended.
2. By `clientTenantId` (the active client).
   → Expected: the partner is among the tenant's relationships.
3. Neither filter.
   → Expected: 400 `relationship_filter_required`.
4. `limit=101`; `partnerId=not-an-id`; a ghost partnerId.
   → Expected: 400; 400; 200 with 0 rows.
**Teardown:** none — read-only.
**Expected (overall):** the relationships of an attributed client are listed and the filters are validated.
**Note:** FAILED 2026-11-06 (TC 2061615, run_20261106_221359): steps 3–4 pass; steps 1–2 return no rows (partner 6adecfba… has active attributions, client 000401 lists `[]`). Empty for every partner / tenant probed, including a tenant just attributed by _014. Logged as BUG-API-067 (2026-11-06); cause to confirm with BE (relationship writer / backfill deployed on staging?).

### API · REFERRAL_ATTRIBUTION

#### PARTNER_API_REFERRAL_ATTRIBUTION_001
**Note (BLOCKED):** Referral-attribution endpoints (GET/POST /v1/partner/referral-links) absent from the deployed spec (confirmed 2026-06-30: 0 referral paths); the 30-day Redis TTL also needs clock control. Unblock when BE ships the referral-links API + a test clock.

#### PARTNER_API_REFERRAL_ATTRIBUTION_002
**Note (BLOCKED):** [API pending 2026-05-27] GET/POST /v1/partner/referral-links — referral attribution endpoints not yet in dev build

#### PARTNER_API_REFERRAL_ATTRIBUTION_003
**Note (BLOCKED):** [API pending 2026-05-27] GET/POST /v1/partner/referral-links — referral attribution endpoints not yet in dev build

#### PARTNER_API_REFERRAL_ATTRIBUTION_004
**Note (BLOCKED):** [API pending 2026-05-27] GET/POST /v1/partner/referral-links — referral attribution endpoints not yet in dev build

### API · CLIENT_HEALTH_MSP

> Partly shipped. The 2026-06-30 note recorded the whole module BLOCKED against `/v1/partner/clients/*`; it shipped under **`/v1/partner/portal/clients`** instead. Re-probed 2026-09-21: the old path is a 404 and the portal path answers 200.
>
> **Re-measured 2026-10-15 (BE guide "Partner Auth Hardening + My Clients and Dashboard APIs" §2, v26 / PR #147) — two statements above are now OUT OF DATE:**
> * There are **three** routes, not two: `GET /clients`, `GET /clients/{clientTenantId}` and `GET /clients/{clientTenantId}/commissions`. The card is keyed on the **clientTenantId** (e.g. `000363`), NOT the attribution `_id` — an attribution id answers 404. `health` and `tickets` are no longer absent; they are **on by default** since PR #147. _002.._009 stay BLOCKED for their own reasons (consent, provisioning, handoff, MSP tier), not because the card is missing.
> * "Automation cannot reach a row" no longer holds. **`POST /v1/sa/deals/assign-tenant`** attaches an EXISTING tenant and stamps a won deal + attribution directly, so the positive path is reachable without `/win` (uncallable while BUG-API-043 is open) and without the provisioning worker. _011.._017 use it.
>
> That setup **mutates shared staging data** — it attaches a real tenant — so _011.._017 share ONE attributed client via the module-scoped `attributed_client` fixture: one attach per run, not one per test. The fixture releases it with `terminate_attribution` **before** deleting the partner. **That order cannot be undone:** delete first and the partner is `suspended`, which freezes attribution mutations (`409 "… frozen until it is reactivated"`) with no reactivate route — the attribution is stranded for good.
>
> Known data gaps the BE guide §3.1 documents, which these TCs **assert** rather than fight: `clientTenantName` is never sent (so **search by name returns nothing**), `clientLifecycleState` is always `active`, `currency` is always `USD`, and commission rows stay empty until accrual is switched on (review finding G5-1).

#### PARTNER_API_CLIENT_HEALTH_MSP_001
**Test Description:** A partner reads its own post-close tenants (GET /sa-partners-api/v1/partner/portal/clients). Proves the envelope, that an empty list is the correct answer rather than an error, and that the read is scoped by the JWT rather than by a query parameter. The detail route belongs to _010 — a partner cannot create an attribution, so it has no id of its own to fetch and the route has no positive case automation can reach.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. The Channel partner's session (`PARTNER_CHANNEL_*`) is the other partner. BLOCKED when the account is not configured.
**Test Steps:**
1. GET My Clients (Referral partner) and the Channel partner's list.
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; total ≥ rows; a non-empty `message`; the two lists share no client tenant.
2. Check every row returned against the portal mapper.
   → Expected: each row carries id/clientTenantId/clientTenantName/arrCents/currency/clientLifecycleState/billingModel/source/attachedAt, and carries NONE of attributionHistory/commissionStructure/suspensionTrigger/partnerId, nor any password/token/secret/credential key.
3. Repeat the GET passing `partnerId` = the Channel partner's id in the query.
   → Expected: `total` unchanged — the scope comes from the JWT, never from the query string.
4. GET with limit=5 and page=1.
   → Expected: at most 5 rows and `total` unchanged — `total` counts the result set, not the page.
**Teardown:** none — read only.
**Expected (overall):** the My Clients read is JWT-scoped, portal-safe, and treats an empty result as a valid 200.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Step 2 is deliberately written to run over whatever rows exist rather than being skipped: the moment provisioning starts working, it is what proves the response is a mapped portal row and not a raw attribution document. Step 3 is the load-bearing one — the BE comment states `partnerId` "never comes from the query string", and this asserts it.

#### PARTNER_API_CLIENT_HEALTH_MSP_010
**Test Description:** Negative counterpart of _001, and where the per-client detail route (GET /portal/clients/{id}) is covered: an attribution id that does not exist, one that is not an id at all, a REAL one owned by another partner, and nonsensical pagination. The route has no reachable positive case — a partner cannot create an attribution — so every case it has is a refusal.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET /portal/clients/{ghost id} using a well-formed id that cannot exist.
   → Expected: a 4xx naming what was not found — never 200 with a record, never 5xx.
2. GET /portal/clients/not-an-id.
   → Expected: HTTP 400.
3. Check the bodies of both refusals.
   → Expected: neither carries client row fields.
4. Discover an attribution owned by ANOTHER partner from the SA-wide list, then GET it through this partner's portal session.
   → Expected: never 200; the SAME status code as the ghost id in step 1, and no row fields in the body — otherwise the difference tells a caller which ids exist and foreign ids can be probed for.
5. GET /portal/clients with limit=-1, limit=0, page='abc'.
   → Expected: HTTP 400 on all three.
**Teardown:** none — the shared account is only read.
**Expected (overall):** every invalid, foreign and nonsensical input is refused, and no refusal discloses whether a record exists.
**Note (FAILED — by design, BUG-API-027):** FAIL (BUG-API-042 — unchanged) 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: Steps 1–4 pass. Step 4 is the load-bearing one and is now proven rather than assumed: attribution `6a72acaea5cf85c2f783548a` (partner `6a71c288a5cf85c2f7834bf8`) answers exactly the same 400 "not found" as a ghost id, so there is no existence oracle. The foreign id is discovered at run time from `GET /v1/sa/partner-attributions`, never hard-coded, and nothing is written to it; if staging ever holds no attribution, the step reports itself UNPROVEN instead of passing silently. Step 5 fails — `limit=-1` is correctly refused with 400, but `limit=0` and `page='abc'` both answer 200. Third endpoint with the same root cause after BUG-API-025 (/v1/sa/deals) and BUG-API-026 (/portal/modules) — one shared fix, not three. Confirm with BE.

#### PARTNER_API_CLIENT_HEALTH_MSP_002
**Note (BLOCKED):** GET /v1/partner/clients/:tenantId/health (usage/renewal/ticket metrics) not implemented.

#### PARTNER_API_CLIENT_HEALTH_MSP_003
**Note (BLOCKED):** GET /v1/partner/clients/:tenantId/tickets (no MSP consent → count + severity only) not implemented. Pairs with _004.

#### PARTNER_API_CLIENT_HEALTH_MSP_004
**Note (BLOCKED):** GET /v1/partner/clients/:tenantId/tickets (with MSP consent → full ticket content) not implemented. Pairs with _003.

#### PARTNER_API_CLIENT_HEALTH_MSP_005
**Note (BLOCKED):** PATCH MSP consent under /v1/partner/clients/* (revoke → content access stops immediately) not implemented.

#### PARTNER_API_CLIENT_HEALTH_MSP_006
**Note (BLOCKED):** POST MSP tenant provision under /v1/partner/clients/* (creates a partner_managed tenant) not implemented.

#### PARTNER_API_CLIENT_HEALTH_MSP_007
**Note (BLOCKED):** MSP handoff/transfer under /v1/partner/clients/* (preserve old history + emit event) not implemented.

#### PARTNER_API_CLIENT_HEALTH_MSP_008
**Note (BLOCKED):** MSP tier qualification (total managed ARR) under /v1/partner/clients/* not implemented; also a downstream calc.

#### PARTNER_API_CLIENT_HEALTH_MSP_009
**Note (BLOCKED):** MSP consent grant/revoke audit under /v1/partner/clients/* (event with actor + timestamps, immediate access change) not implemented.

#### PARTNER_API_CLIENT_HEALTH_MSP_011
**Test Description:** The client card is seven INDEPENDENT sections (`header`, `health`, `tickets`, `narrative`, `renewal`, `commissions`, `commissionTerms`), each either `{available: true, data}` or `{available: false, reason}`. A partner screen renders them separately, so one unavailable section must never take the card down with it. Every section is checked and failures collected, so one broken section does not hide the rest.
**Setup (precondition):** The shared `attributed_client` (module fixture): an existing staging tenant attached to the FIXED Referral partner via `POST /v1/sa/deals/assign-tenant` (attribution terminated on teardown, partner never deleted), read through the Referral admin's portal session.
**Test Steps:**
1. The card answers on the CLIENT TENANT id.
   → Expected: HTTP 200 and `data.clientTenantId` equals the id that was asked for (an attribution id would 404).
2. Every documented section is present and well-formed.
   → Expected: all seven sections exist; each has a boolean `available`; available ⇒ a `data` key; unavailable ⇒ a `reason` from NOT_ENABLED / UNAVAILABLE / CLIENT_INACTIVE / NO_DATA.
3. An unavailable section does not fail the card.
   → Expected: unavailable and available sections coexist in one 200 response; a card where EVERY section is unavailable leaves independence unproven and is reported.
4. `header` mirrors the list row for the same client.
   → Expected: `id`, `clientTenantId`, `arrCents`, `currency`, `billingModel`, `source` are identical on the card and in `GET /clients`; `clientTenantName` absent is accepted as the documented gap.
5. The card leaks no internal or sensitive field.
   → Expected: no `attributionHistory`, `commissionStructure`, `suspensionTrigger`, `partnerId`, and no password/token/secret/credential anywhere in the body.
**Teardown:** the module fixture terminates the attribution (two-eye, `approvedBy` = QA approver), releasing the tenant for the next run; the fixed partner is never deleted.
**Expected (overall):** The card renders seven independent, well-formed sections and discloses nothing internal.
**Note:** PASSED 2026-11-03 (run_20261103_132149) on the fixed Referral partner. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-15, run_20261015_152223). Measured on a fresh attach: `header` available, `health` NO_DATA, `tickets` available with zero counts, `narrative`/`renewal` NOT_ENABLED, `commissions` available and empty, `commissionTerms` NOT_ENABLED.

#### PARTNER_API_CLIENT_HEALTH_MSP_012
**Test Description:** `health` is served from the tenant service, so BOTH outcomes are correct: real data, or an unavailable section naming why. What must never happen is a third shape — available but malformed, or unavailable with a reason outside the documented set.
**Setup (precondition):** The shared `attributed_client` (module fixture): an existing staging tenant attached to the FIXED Referral partner via `POST /v1/sa/deals/assign-tenant` (attribution terminated on teardown, partner never deleted), read through the Referral admin's portal session.
**Test Steps:**
1. Read the card and locate `health`.
   → Expected: the section exists and carries a boolean `available`.
2. Unavailable names a documented reason.
   → Expected: when unavailable, `reason` ∈ NOT_ENABLED / UNAVAILABLE / CLIENT_INACTIVE / NO_DATA.
3. Available health carries the documented shape.
   → Expected: when available, `asOf`, `window`, `users`, `modules`, `score`, `status`, `subScores` are present; `status` ∈ HEALTHY / AT_RISK / CRITICAL; `users.activePercent` is a number or **null**, and must be null (not 0) when there are no licensed users so the UI can show "n/a".
**Teardown:** Shared fixture (see _011).
**Expected (overall):** The health section is either well-formed data or a declared reason — never a third shape.
**Note:** PASSED 2026-11-03 (run_20261103_132149) on the fixed Referral partner. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-15). Observed `NO_DATA`, which is the common case: the tenant service holds no usage record for a freshly attached client.

#### PARTNER_API_CLIENT_HEALTH_MSP_013
**Test Description:** The other tenant-service section. Beyond its shape there is one property worth holding the BE to: the per-severity counts must sum to `openTotal`, otherwise the tile shows a total that disagrees with its own breakdown.
**Setup (precondition):** The shared `attributed_client` (module fixture): an existing staging tenant attached to the FIXED Referral partner via `POST /v1/sa/deals/assign-tenant` (attribution terminated on teardown, partner never deleted), read through the Referral admin's portal session.
**Test Steps:**
1. Read the card and locate `tickets`.
   → Expected: the section exists and carries a boolean `available`.
2. Available tickets carry asOf + every severity.
   → Expected: when available, `asOf` and an integer `openTotal` are present and `openBySeverity` has all of P1, P2, P3, P4, UNSPECIFIED.
3. The severity breakdown sums to openTotal.
   → Expected: the integer values of `openBySeverity` add up to `openTotal` exactly.
**Teardown:** Shared fixture (see _011).
**Expected (overall):** The tickets section is well-formed and its counts reconcile with their own total.
**Note:** PASSED 2026-11-03 (run_20261103_132149) on the fixed Referral partner. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-15). Observed `available` with `openTotal=0` and every severity 0 — the counts reconcile.

#### PARTNER_API_CLIENT_HEALTH_MSP_014
**Test Description:** The partner may see the TERMS that will apply (rate, table version, accrual flag, the date eligibility ends) but never a figure — an amount here would be a commission disclosed outside the commissions section. `data: null` is a legitimate *available* answer ("no recurring terms apply") and must not be confused with an unavailable section.
**Setup (precondition):** The shared `attributed_client` (module fixture): an existing staging tenant attached to the FIXED Referral partner via `POST /v1/sa/deals/assign-tenant` (attribution terminated on teardown, partner never deleted), read through the Referral admin's portal session.
**Test Steps:**
1. Read the card and locate `commissionTerms`.
   → Expected: the section exists and carries a boolean `available`.
2. `available` with null data is a valid answer.
   → Expected: `available: true` with `data: null` passes; with data, `rate` is a number and a fraction between 0 and 1 (0.2 = 20%).
3. No monetary amount is disclosed here.
   → Expected: no field whose name contains `cents` or `amount`.
**Teardown:** Shared fixture (see _011).
**Expected (overall):** commissionTerms shows terms, not money.
**Note:** PASSED 2026-11-03 (run_20261103_132149) on the fixed Referral partner. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-15). Observed `NOT_ENABLED` on a referral attach made without a `commissionStructure`. The BE guide §2.2 shows this section *available* with a rate, so the available branch is exercised the moment an attach carries commission terms.

#### PARTNER_API_CLIENT_HEALTH_MSP_015
**Test Description:** The card carries only the first page of commissions; `GET /clients/{clientTenantId}/commissions` is the "load more" behind it. An empty list is the correct answer today (accrual from billing is not switched on — BE review finding G5-1), so this TC holds the CONTRACT, not a row count: a valid envelope, paging that is validated, and a `total` that agrees with the card's own commissions section.
**Setup (precondition):** The shared `attributed_client` (module fixture): an existing staging tenant attached to the FIXED Referral partner via `POST /v1/sa/deals/assign-tenant` (attribution terminated on teardown, partner never deleted), read through the Referral admin's portal session.
**Test Steps:**
1. The history answers with a list envelope.
   → Expected: HTTP 200 with a list `data` and an integer `total`.
2. Rows, when present, carry the documented fields.
   → Expected: each row has `id`, `commissionType`, `status`, `netAmountCents`, `currency`; a `paid` row also has `paidAt`. An empty list is the correct answer and is reported, not failed.
3. `total` agrees with the card's commissions section.
   → Expected: the card's `commissions.data.total` equals this route's `total` — the same client's commission count must not differ per route.
4. Paging is validated, not silently ignored.
   → Expected: `limit=0`, `limit=101` and `skip=-1` are each refused with 400 (documented range 1–100), never a 200 and never a 5xx.
**Teardown:** Shared fixture (see _011).
**Expected (overall):** The commission history envelope, paging rules and totals hold even while the list is legitimately empty.
**Note:** PASSED 2026-11-03 (run_20261103_132149) on the fixed Referral partner. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-15). `data: []`, `total: 0` and the card agreed; the three bad paging values were all refused.

#### PARTNER_API_CLIENT_HEALTH_MSP_016
**Test Description:** Negative. The BE ships a single filter value on purpose: `renewal_this_quarter` and `at_risk` are refused with 400 BECAUSE the data behind them does not exist yet. A filter that is quietly ignored would be worse than one that is refused — the partner would read an unfiltered list believing it was filtered. All cases run and failures are collected.
**Setup (precondition):** The fixed Referral admin's portal session (the shared client is not required — this is a list-level rule).
**Test Steps:**
1. `filter=all` is accepted.
   → Expected: HTTP 200 with a valid list envelope.
2. The not-yet-built filters are refused, not ignored.
   → Expected: `filter=renewal_this_quarter` and `filter=at_risk` each answer 400.
3. A value outside the enum is refused the same way.
   → Expected: `filter=bogus` answers 400 — the OpenAPI enum lists `all` alone.
**Teardown:** Shared fixture (see _011).
**Expected (overall):** Only the documented filter value is accepted; the rest are refused rather than ignored.
**Note:** PASSED 2026-11-03 (run_20261103_132149) on the fixed Referral partner. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-15). Supersedes the plan's `PARTNER_UI_MY_CLIENTS_007` / `_008`, which were written expecting those two filters to WORK — per the BE guide they are refused on purpose.

#### PARTNER_API_CLIENT_HEALTH_MSP_017
**Test Description:** Negative, and the load-bearing security property of this feature. A client that is not yours, one that never existed and one that is not an id at all must be refused IDENTICALLY — if they differ, a partner can learn which tenant ids are BlazeUp customers by reading the difference. The partner's OWN client answering 200 is what proves the refusals are a real decision rather than a route that always 404s. The foreign client id is DISCOVERED from the SA-wide attribution list at run time, never hard-coded, and nothing is written to it.
**Setup (precondition):** The shared `attributed_client` (module fixture): an existing staging tenant attached to the FIXED Referral partner via `POST /v1/sa/deals/assign-tenant` (attribution terminated on teardown, partner never deleted), read through the Referral admin's portal session.
**Test Steps:**
1. The partner's OWN client answers 200.
   → Expected: HTTP 200 — the route does not simply 404 everything.
2. A ghost id and a malformed id are both refused.
   → Expected: `000000000000000000000000` and `not-an-id` each answer 4xx, never 200 and never 5xx.
3. A REAL client of another partner is refused too.
   → Expected: a `clientTenantId` discovered from another partner's attribution is refused, never 200. If staging holds no foreign attribution the step reports itself UNPROVEN rather than passing silently.
4. The refusals are indistinguishable.
   → Expected: ghost, malformed and foreign all answer the SAME status, and none of them echoes client row fields.
**Teardown:** Shared fixture (see _011).
**Expected (overall):** Every id that is not this partner's client is refused identically, so the route is no existence oracle.
**Note:** PASSED 2026-11-03 (run_20261103_132149) on the fixed Referral partner. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-15). All three refusals were **404**. ⚠️ This conflicts with `PARTNER_API_CLIENT_HEALTH_MSP_010` step 3, which still expects **400** for a malformed id (BUG-API-042): under the current uniform-404 contract a 400 would itself be the leak this TC guards against. _010 needs re-scoping and BUG-API-042 re-reading before it is treated as a defect.

### API · COMMISSIONS_PAYOUTS

> Spec (confirmed 2026-06-30): commission endpoints EXIST (/v1/sa/commissions + /approve /mark-paid /dispute /clawback, /v1/partner/portal/commissions + /summary /dispute, /v1/sa/rate-table). ABSENT: waiver, spiff, approve-payout, payout-batch.
> **v1 commission-creation model (LLD `commission-recurring-accrual`, SHIPPED — updated 2026-09-30):** a commission row is created by **ACCRUAL from `payment.gateway.payment.succeeded`** (→ `ACCRUED` status), **NOT** by the deal-win pipeline. Preconditions to get any row: `COMMISSION_ACCRUAL_ENABLED=true` + a WON **referral/co-sell** deal (reseller excluded) with `goLiveAt` + a payment-succeeded event inside `goLiveAt + 12mo`. Clawback is **refund-driven 100%** (`payment.refunded` → adjustment), not "50% on churn". **Bands NN/EN/EE and waiver/payout-batch are NOT built in v1.** Lifecycle TCs below are blocked on this accrual flow (flag + payment-event trigger), not on DEAL_018.

#### PARTNER_API_COMMISSIONS_PAYOUTS_001
**PROPOSED DROP (2026-11-17): v1 has no EE band, so there is no "lowest rate" to assert; the flat rate is covered by PARTNER_API_COMMISSIONS_PAYOUTS_025.**
**Note (SUPERSEDED by v1 — REWRITE):** Original "renewal EE → lowest rate" tested the EE lifecycle **band** — the lowest tier of the NN→EN→EE taper. **v1 SHIPPED has no bands** (LLD `commission-recurring-accrual` §13): a single flat deal-stamped rate, no EE tier, no rate tapering over the deal's life. There is no "lowest rate" to assert. → Either DROP, or re-scope to the flat-rate accrual already covered by TENANT_PROVISIONING_ATTRIBUTION_005/006. **Note:** commission is created by `payment.gateway.payment.succeeded` accrual, NOT the win pipeline.

#### PARTNER_API_COMMISSIONS_PAYOUTS_002
**Test Description:** SA lists the commission ledger: GET /sa-partners-api/v1/sa/commissions returns a paginated, filterable, well-formed ledger.
**Test Steps:**
1. GET /v1/sa/commissions (page=1, limit=5).
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}.
2. Verify pagination.
   → Expected: returned page size ≤ requested limit (5).
3. Verify each entry's schema + no sensitive leak (data-dependent).
   → Expected: each entry carries an id and a valid status enum (earned/pending_approval/approved/paid/disputed/clawback/cancelled); no password/token/secret key. WARN-skips if the ledger is empty.
4. Verify a status filter returns only matching entries (data-dependent).
   → Expected: status=<first entry's status> returns only that status. WARN-skips if empty.
**Expected (overall):** Commission-ledger list returns a correct, paginated, filterable, non-sensitive envelope.
**Note:** PASSED. Read-only (no setup/cleanup). **v1:** commission rows are created by **accrual** (`payment.gateway.payment.succeeded` → `ACCRUED`), not on deal-win — with the accrual flag off / no payment events on staging the ledger is legitimately empty → steps 3–4 WARN-skip; the list contract still holds. Note the status enum now includes `accrued` (add it to step 3's valid-status set). Negative (invalid filter/pagination) counterpart is _017.

#### PARTNER_API_COMMISSIONS_PAYOUTS_003
**Test Description:** The partner disputes its own ACCRUED commission on the portal (`POST /v1/partner/portal/commissions/{id}/dispute`) → `disputed`, reason stored. Counterparts: a second dispute → 409, a blank reason → 400, another partner's commission → not found and untouched (same answer as an id that does not exist), a PAID commission → 400.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal`: an EXISTING won Referral deal of the fixed Referral partner (same rules as _025; none → BLOCKED). Each commission below is accrued fresh by one simulated 1,200 USD payment (`POST /v1/sa/admin/test-payment-event`) and polled until its ACCRUED row appears. QA approver available. Portal session of the Referral partner (`referral_portal`; must be the deal's partner, else BLOCKED). Two ACCRUED commissions + one approved and marked PAID.
**Test Steps:**
1. The partner disputes its ACCRUED commission → DISPUTED.
   → Expected: 200/201; `status=disputed` in the response and on the SA read; `disputeReason` = the reason sent.
2. Disputing it again is a conflict.
   → Expected: 409.
3. A blank reason is refused, the commission untouched.
   → Expected: reason "   " → 400; status stays `accrued`.
4. Another partner's commission is not found and untouched.
   → Expected: an id that does not exist → 404; another partner's open commission (from the SA list) → 404, the same answer as the ghost id (no existence oracle); its status unchanged.
5. A PAID commission cannot be disputed.
   → Expected: 400; status stays `paid`.
**Teardown:** none — the commissions stay on the shared deal (one DISPUTED, one ACCRUED, one PAID per run).
**Expected (overall):** a partner can dispute only its own open commission, once, with a reason.
**Note:** FAILED 2026-11-05 (TC 2060303, run_20261105_154559) at step 4 only (**BUG-API-066**, Open, logged 2026-11-06): both the ghost id and another partner's commission answer **400** "Commission … not found" instead of 404 — the same answer for both, so nothing leaks, but the status contradicts its own message. Steps 1–3 and 5 pass. Step 4 soft-collects. Unblocked 2026-11-05: a real commission now accrues through the BE's test tool (was BLOCKED: no commission id).

#### PARTNER_API_COMMISSIONS_PAYOUTS_004
**Note (BLOCKED):** Product-failure waiver POST /v1/partner/commissions/:id/waiver absent from the spec (2026-06-30). Unblock when BE ships the waiver endpoint.

#### PARTNER_API_COMMISSIONS_PAYOUTS_005
**Note (BLOCKED):** Waiver decision / final-outcome event endpoint absent (no waiver path, 2026-06-30). Pairs with _004/_012.

#### PARTNER_API_COMMISSIONS_PAYOUTS_006
**Test Description:** SA upserts a commission rate (POST /sa-partners-api/v1/sa/rate-table): the new rate is stored in place and the prior value is kept under previousRate (a one-level version trail); no duplicate row is created.
**Setup (precondition):** GET the rate table; pick an EXISTING combo (tier, dealType, commissionType) and capture its original rate + clawbackWindowDays. Register a teardown that RESTORES the original rate (there is no DELETE endpoint, so the test never creates a new combo).
**Test Steps:**
1. Upsert the SAME combo with a new rate.
   → Expected: accepted (HTTP 201, envelope statusCode 200); confirm message.
2. Verify the new rate is stored + the prior value is kept under previousRate (version trail).
   → Expected: stored rate == new rate; previousRate.rate == the original rate; the combo (tier/dealType/commissionType) is unchanged.
3. Verify GET reflects the new rate AND the combo is still exactly ONE row (in-place, no duplicate).
   → Expected: one matching row with the new rate and the same _id.
4. Repeat the upsert with a 2nd new rate (mutating action — probe the repeat behavior).
   → Expected: in-place update — still one row; rate == 2nd value; previousRate advances to the 1st value (not a duplicate create).
**Teardown:** restore the combo's original rate.
**Expected (overall):** Rate upsert stores the new rate in place, versions the prior value via previousRate, and never duplicates the combo.
**Note:** PASSED. Endpoint is POST /v1/sa/rate-table (plan said "PUT /internal/commission/rates" — method PUT→POST, path renamed). rate constraint 0..1. The "cached" (Redis invalidation) side is internal / not API-observable (see _014). Mutating upsert → no separate duplicate-create idempotency TC (repeat is in-place, verified in step 4). Negative counterpart is _018.

#### PARTNER_API_COMMISSIONS_PAYOUTS_007
**Note (BLOCKED):** Two-approver "approve over threshold" needs /v1/sa/commissions/{id}/approve-payout (dual approval), absent from the spec — only a single POST /{id}/approve exists. Also needs a commission record.

#### PARTNER_API_COMMISSIONS_PAYOUTS_008
**Note (BLOCKED):** Referral-attribution endpoints absent (0 referral paths, 2026-06-30) + 40-day TTL needs clock control. Same root as REFERRAL_ATTRIBUTION_003.

#### PARTNER_API_COMMISSIONS_PAYOUTS_009
**Note (BLOCKED):** Referral-link endpoints absent (0 referral paths, 2026-06-30). "Referral-link signup → notification + commission trigger" needs the referral path.

#### PARTNER_API_COMMISSIONS_PAYOUTS_010
**Test Description:** The SA claws back a PAID commission (manual clawback, `POST /v1/sa/commissions/{id}/clawback`) → `clawback`, the whole net amount, reason stored. Counterparts on the same commission: not PAID yet → 400, more than the net amount → 400, a second clawback → 400.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal`: an EXISTING won Referral deal of the fixed Referral partner (same rules as _025; none → BLOCKED). Each commission below is accrued fresh by one simulated 1,200 USD payment (`POST /v1/sa/admin/test-payment-event`) and polled until its ACCRUED row appears. QA approver available. One ACCRUED commission.
**Test Steps:**
1. Clawback while ACCRUED (not paid) is refused.
   → Expected: 400 ("Clawback can only be applied to PAID commissions"); status stays `accrued`.
2. Approve, then mark paid → PAID.
   → Expected: approval-config (1 approver = QA approver) + approver approve → 200/201; mark-paid → 200/201; status `paid`.
3. Clawback more than the net amount is refused.
   → Expected: `clawbackAmountCents` = net + 1 → 400; status stays `paid`.
4. Clawback with a reason → CLAWBACK, the whole net amount.
   → Expected: 200/201; status `clawback`; `clawbackAmountCents` = the net amount (whole units, ADR 029); `clawbackReason` = the reason sent.
5. A second clawback is refused (no longer PAID).
   → Expected: 400, message names PAID; status stays `clawback`.
**Teardown:** none — the clawed-back commission stays on the shared deal.
**Expected (overall):** only a PAID commission can be clawed back, once, for at most its net amount.
**Note:** PASSED 2026-11-05 (TC 2060310, run_20261105_154435). Re-scoped 2026-11-05 to the MANUAL clawback: the v1 automatic clawback is refund-driven (`payment.gateway.payment.refunded` → a 100% debit adjustment) and the BE's test tool publishes only `payment.succeeded`, so the refund path is not covered. A second clawback answers 400, not 409: the BE checks "is it PAID" before the swap; its 409 is only for two clawbacks racing. BE does not check the clawback window on the manual path (origin/v26 2026-11-04). Original (PRD "50% clawback on churn within 12 months") superseded by v1.

#### PARTNER_API_COMMISSIONS_PAYOUTS_011
**Test Description:** A payment on a WON **reseller** client accrues NO commission. G5 Q8/Q28: a reseller earns the wholesale margin, never a commission (`ACCRUABLE_DEAL_TYPES = {REFERRAL, CO_SELL}`). Re-scoped from the original "reseller churn → no clawback": with no commission row there is nothing to claw back.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (the test payment event accepts only the internal `x-api-key`; BLOCKED otherwise). A WON reseller deal with a provisioned tenant already on staging (the shared Channel partner's E2E wins) — found at run time, BLOCKED if none. The module's won Referral deal (fixture `won_referral_deal`) serves as the control.
**Test Steps:**
1. Record the reseller deal's commission rows.
   → Expected: the count is recorded (0 on a clean deal).
2. Pay on the reseller client (`POST /v1/sa/admin/test-payment-event`, 1,200 USD), then a control payment on the won Referral client.
   → Expected: both answer 200.
3. The control accrued; the reseller payment did not.
   → Expected: the control invoice has 1 row on the Referral deal (proof the earlier event was consumed); the reseller deal's row count is unchanged and no row carries the reseller invoice.
**Teardown:** none for the reseller deal (nothing is written); the Referral fixture tears itself down.
**Expected (overall):** a reseller never receives a commission row from a client payment.
**Note:** Not run since 2026-11-05 — deferred: the Referral flow (_025) goes first and dev is reworking the Reseller workflow (reseller deals answer 403 capability_required). Its control payment now uses the existing Referral deal picked by `won_referral_deal`. Earlier: BLOCKED 2026-11-02/03 (TC 2060311) by **BUG-API-060** (same fixture as _025). Built 2026-11-02; first run pending the internal api-key. The BE logs the skip as `accrual_skip` / `accrual_no_won_deal` — not asserted (logs are not reachable from the API).
#### PARTNER_API_COMMISSIONS_PAYOUTS_012
**Note (BLOCKED):** Waiver SLA/decision + ledger-credit endpoint absent (no waiver path, 2026-06-30). Pairs with _004/_005.

#### PARTNER_API_COMMISSIONS_PAYOUTS_013
**Note (BLOCKED):** SPIFF programme POST /internal/commission/spiff absent from the spec (0 spiff paths, 2026-06-30).

#### PARTNER_API_COMMISSIONS_PAYOUTS_014
**COVERED (2026-11-17) by PARTNER_API_COMMISSIONS_PAYOUTS_006 (rate-table update persists and is read back) and PARTNER_UI_SA_PARTNER_MODULE_009; the Redis cache invalidation itself has no API to observe.**
**Note (BLOCKED):** POST /v1/sa/rate-table exists (the update), but "Redis cached rates invalidated" is an internal side-effect with no API to observe. Re-scope to "update persists + reflected on next read" (overlaps _006), or keep blocked for the literal cache-invalidation assertion.

#### PARTNER_API_COMMISSIONS_PAYOUTS_015
**Test Description:** Two partners' commission ledgers stay separate. The plan names "Pack vs Channel"; staging has no Pack partner type, so the two fixed partners of different types stand in — Referral and Channel: each portal ledger holds only its own rows, no row is in both, and the SA ledger filtered by each partner lists exactly that partner's portal rows.
**Setup (precondition):** The fixed Referral and Channel partners' portal sessions; both already hold commissions (BLOCKED otherwise). Read-only.
**Test Steps:**
1. Read each partner's whole portal ledger.
   → Expected: every row's `partnerId` is that partner.
2. Compare the two ledgers.
   → Expected: no commission id in both.
3. GET /v1/sa/commissions?partnerId= for each partner.
   → Expected: exactly the same ids as that partner's portal ledger.
**Teardown:** none — read only.
**Expected (overall):** one partner's revenue never shows in, or leaks from, another's ledger.
**Note:** PASS 2026-11-17 (TC 2060315; Referral 56 rows, Channel 3). Was BLOCKED while no commission existed (accrual now runs on staging — COMMISSIONS_PAYOUTS_025).

#### PARTNER_API_COMMISSIONS_PAYOUTS_016
**Test Description:** The full payout-account CRUD chain a partner admin owns — list, add, promote to primary, remove — with every response searched for the raw account number, routing number and IBAN that were sent. GET/POST /sa-partners-api/v1/partner/portal/bank-accounts, PATCH …/{accountId}/primary, DELETE …/{accountId}.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET the payout accounts.
   → Expected: HTTP 200, empty list — otherwise the adds below prove nothing.
2. POST a complete US `bank_transfer` account (all required + optional fields).
   → Expected: HTTP 201; every non-sensitive field echoed unchanged; `payoutMethod` within (bank_transfer|swift|wise|paypal); `status` = `unverified`; `accountNumberMasked` present, ending in the real last 4 and NOT equal to the full number.
3. GET the list again.
   → Expected: exactly 1 account and it is `isPrimary` — the sole account must be the payout destination. No raw `accountNumber`/`routingNumber`/`iban` field, and none of those VALUES anywhere in the body.
4. POST a second, different account (SWIFT/IBAN), then PATCH it to primary.
   → Expected: `ibanMasked` present and not the full IBAN; the PATCH returns BOTH accounts and exactly one carries `isPrimary` — the promoted one. The demotion happens in the same atomic write.
5. DELETE the non-primary account.
   → Expected: HTTP 200 with the remaining account only, still primary.
6. DELETE the last (primary) account.
   → Expected: HTTP 200, empty list — the primary may be removed when it is the last one.
**Teardown:** every payout account on file is deleted (the TC asserts the list was empty first).
**Expected (overall):** the chain works end to end and no raw banking identifier is ever returned.
**Note:** PASS (failed once in the first run, cause not reproduced: 2 reruns + a manual run correct) 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. **The old BLOCKED note was wrong on one point and right on another.** Wrong: it said there is "no payout/banking endpoint" — `/v1/partner/portal/bank-accounts` exists and ships all four routes. Right: CSFLE *encryption at rest* is a storage property and still cannot be confirmed through the API. What this TC proves is the API-observable half of §9.3 — the raw identifiers are never returned, asserted by searching each response body for the literal digits sent, not merely by checking the field name is absent (`toBankAccountView` strips `accountNumber`/`routingNumber`/`iban`). At-rest encryption still needs a DB/infra review. The 409 guard on removing a primary while others exist is covered by _021, the duplicate guard by _022.

#### PARTNER_API_COMMISSIONS_PAYOUTS_017
**Test Description:** Negative counterpart of _002 (commission ledger): invalid filter/pagination is rejected with the correct code (never 5xx). All cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/commissions with the param under test)
1. Bad status enum ('bogus') → **400** 'status must be one of'.
2. Malformed partnerId ('not-an-id') → **400** 'partnerId must be a mongodb id'.
3. page=0 → **400** 'skip must be a non-negative integer'.
4. page=-1 → **400** 'skip must be a non-negative integer'.
5. limit over max (999999) → **400** 'limit must not exceed 100'.
6. limit=0 → **200** (leniently defaulted — observed, never 5xx).
**Expected (overall):** Validated invalid filter/pagination → 400; limit=0 defaults gracefully; never 5xx.
**Note:** PASSED. New negative line paired with _002 (read-only GET → no idempotency TC). limit=0 is leniently defaulted (200) — a weak-validation note to confirm with BE.

#### PARTNER_API_COMMISSIONS_PAYOUTS_018
**Test Description:** Negative counterpart of _006 (rate upsert): invalid input is rejected with 400 + a field-level message BEFORE any write (no combo created/mutated). All cases run (failures collected).
**Test Steps:** (each case = one POST /v1/sa/rate-table with the field under test broken)
1. Invalid tier enum ('platinum') → **400** 'tier must be one of'.
2. Invalid dealType enum ('wholesale') → **400** 'dealType must be one of'.
3. Invalid commissionType enum ('bogus') → **400** 'commissionType must be one of'.
4. Missing tier → **400** 'tier must be one of'.
5. Missing dealType → **400** 'dealType must be one of'.
6. Missing commissionType → **400** 'commissionType must be one of'.
7. Missing rate → **400** message mentions "rate must".
8. Negative rate (-0.1) → **400** 'rate must not be less than 0'.
9. Rate over 1 (1.5) → **400** 'rate must not be greater than 1'.
10. Non-numeric rate ('abc') → **400** 'rate must be a number'.
**Expected (overall):** Every invalid rate upsert is rejected with 400 and nothing is persisted (rate must be 0..1). No teardown needed (no write).
**Note:** PASSED. New negative line paired with _006.

#### PARTNER_API_COMMISSIONS_PAYOUTS_021
**Test Description:** Negative counterpart of _016, covering three refusal classes on the payout routes: DTO validation, state guards, and admin-only authorization proven with a real `viewer` session.
**Setup (precondition):** The fixed Referral partner's ADMIN portal session (no payout account on file — else BLOCKED), plus the session of its fixed Viewer test member (`test_members.referral`, reset by SA).
**Test Steps:**
1. POST an account with each required field (`label`, `accountHolderName`, `bankName`, `countryCode`, `currency`, `payoutMethod`) missing in turn.
   → Expected: HTTP 400 each time, and the message names the missing field.
2. POST with `payoutMethod='carrier_pigeon'`.
   → Expected: HTTP 400 listing bank_transfer|swift|wise|paypal.
3. Add two accounts, then DELETE the PRIMARY one while the other still exists.
   → Expected: HTTP 409 — the partner must not be left without a chosen payout destination.
4. DELETE and PATCH …/primary with a ghost account id.
   → Expected: 4xx on both, never 2xx and never 5xx.
5. Using the VIEWER session, call all four routes.
   → Expected: HTTP 403 on every one, and no account created by the refused writes.
**Teardown:** every payout account the TC added is deleted.
**Expected (overall):** every invalid payload, illegal state transition and non-admin caller is refused.
**Note:** PASS 2026-11-03 on a fixed test member — until then the TC invited a throwaway user, which no longer signs in without the e-mailed activation link (KYB/KYC flow) and is capped by the invite rate limit. Earlier: PASSED. Measured 2026-09-23: all six required-field omissions → 400 naming the field; bad enum → 400 listing all four methods; removing the primary while another exists → **409**; ghost id → **404** on both DELETE and PATCH; the viewer → **403** on all four routes. Step 5 is the rule-5 "different role" case and is proven with an actual login rather than by reading the guard.

#### PARTNER_API_COMMISSIONS_PAYOUTS_022
**Test Description:** Rule-8 duplicate/idempotency as its own TC: adding the same payout account twice.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. POST the identical payload a second time.
   → Expected: HTTP 400 saying the account is already on file, AND the partner still holds exactly ONE account.
2. POST the same account number with different spacing (` 0001 2345 6789 `).
   → Expected: also caught as a duplicate — the guard compares normalised values, not literal strings. If accepted, the partner must still not end up with two.
3. POST a genuinely different account (SWIFT/IBAN).
   → Expected: accepted, a new id, two accounts on file, and the primary still the first account.
**Teardown:** every payout account on file is deleted (the TC asserts the list was empty first).
**Expected (overall):** a repeat is rejected outright and never produces a second record, while a distinct account is still accepted.
**Note:** PASS (failed once in the first run, cause not reproduced: 2 reruns + a manual run correct) 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. The backend's answer is REJECT (not idempotent no-op): 400 "This payout account is already on file for the partner". Step 2 confirms `normaliseAccountField` strips formatting before comparing. Step 3 exists so the guard is shown to be correct rather than merely over-broad — a duplicate check that refused everything would pass steps 1–2.

#### PARTNER_API_COMMISSIONS_PAYOUTS_019
**Test Description:** GET /sa-partners-api/v1/sa/commissions/summary - the four SA-wide cents totals over every partner. Asserts the envelope, the types, the sign, and that the totals do not contradict the ledger they summarise.
**Setup (precondition):** None - read-only.
**Test Steps:**
1. GET the summary.
   -> Expected: HTTP 200; `data` carries totalEarnedCents, totalPendingCents, totalPaidCents, clawbackExposureCents; a non-empty `message`.
2. Check each total.
   -> Expected: an `int` (never a float - cents accumulating rounding error across a ledger is a real defect, and never a bool) and `>= 0`, including clawback exposure which is a positive magnitude.
3. Check for credential material.
   -> Expected: no password/token/secret/credential key.
4. Cross-check against GET /v1/sa/commissions.
   -> Expected: if the ledger is empty, every total is 0 - a figure with no rows behind it is invented. If it holds rows, at least one total is > 0 and totalPaidCents <= totalEarnedCents.
**Teardown:** none.
**Expected (overall):** the summary is well-formed, non-negative and derived from the ledger.
**Note:** PASSED. Measured 2026-09-23: all four totals 0, and the ledger is empty - consistent. Asserting a specific figure is impossible (a commission only accrues after the provisioned tenant's first payment, see G1), which is exactly why step 4 exists: it is what would catch a summary that stopped reading the ledger, and it stays meaningful once real commissions appear.

#### PARTNER_API_COMMISSIONS_PAYOUTS_023
**Test Description:** Negative counterpart of _019, and where GET /v1/sa/commissions/{id} is covered. Automation cannot create a commission (G1), so every case that route has is a refusal.
**Setup (precondition):** None - read-only.
**Test Steps:**
1. GET /v1/sa/commissions/{ghost id}.
   -> Expected: a 4xx - never 200 with a record, never 5xx.
2. GET /v1/sa/commissions/not-an-id.
   -> Expected: HTTP 400.
3. GET /v1/sa/commissions/summary again, treating `summary` as a literal id.
   -> Expected: HTTP 200 with the totals - `summary` is declared before `:id` and must never be swallowed by it.
4. List with status='bogus', partnerId='not-an-id', then a ghost partnerId.
   -> Expected: 400, 400, then 200 with total = 0.
**Teardown:** none.
**Expected (overall):** every invalid id and filter is refused, and an empty result is distinguished from an error.
**Note:** PASSED. Measured 2026-09-23: ghost id -> 400, malformed id -> 400, `summary` still resolves to its own route, bad status -> 400, malformed partnerId -> 400, ghost partnerId -> 200 empty. Step 3 guards a route-ordering regression that would be invisible otherwise: if `:id` were declared first, `summary` would start answering "commission not found" and the SA dashboard would simply show nothing.

#### PARTNER_API_COMMISSIONS_PAYOUTS_020
**Test Description:** A partner reads its own commission ledger (GET /sa-partners-api/v1/partner/portal/commissions). An empty ledger is the correct answer for every partner on staging, so the TC asserts the properties that survive that rather than the contents.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET the ledger.
   -> Expected: HTTP 200; envelope {statusCode, data[], total, message}; `total` not smaller than the page returned; no password/token/secret/credential key on any row.
2. Filter by each of the eight statuses (earned, accrued, pending_approval, approved, paid, disputed, clawback, cancelled).
   -> Expected: HTTP 200 on each, and any row returned carries the status asked for.
3. GET /portal/commissions/summary and compare with step 1.
   -> Expected: the four cents totals are present, and if the ledger is empty EVERY total is 0 — a figure with no rows behind it is invented. If the ledger has rows, at least one total is > 0.
4. Repeat the list with `partnerId` set to a foreign id in the query.
   -> Expected: `total` unchanged — the controller takes partnerId from the JWT twice over and never from the query.
**Teardown:** none — the shared account is only read.
**Expected (overall):** the ledger is JWT-scoped, its enum is fully wired, and it agrees with its own summary.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. No commission exists anywhere on staging — a row only accrues after a provisioned tenant's first payment (G1) — so the ledger's CONTENTS are out of reach and this TC says so rather than pretending otherwise. Step 3 is the one that keeps its value once commissions appear: it compares two views of the same data instead of checking a constant, so an empty ledger with non-zero totals fails today and a drifted summary fails later. Step 2 cannot show that a filter NARROWS on an empty ledger, but it does show a legitimate status is not rejected — which is what breaks if the enum drifts from the schema.

#### PARTNER_API_COMMISSIONS_PAYOUTS_024
**Test Description:** Negative counterpart of _020: a status outside the enum, and nonsensical pagination.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET the ledger with status='bogus'.
   -> Expected: HTTP 400 listing all eight allowed statuses.
2. GET the ledger with limit=-1, limit=0, page='abc'.
   -> Expected: HTTP 400 on all three.
**Teardown:** none — the shared account is only read.
**Expected (overall):** every invalid status and page value is refused.
**Note (FAILED — by design, BUG-API-030):** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: Step 1 passes. Step 2 fails — `limit=-1` is correctly refused with 400 ("Invalid pagination: limit must be a positive integer") but `limit=0` and `page='abc'` both answer 200. Both returned 0 rows, but only because the ledger is empty: the value was ACCEPTED rather than rejected, so the row count proves nothing about the guard. This is the **fifth** endpoint with the identical root cause after BUG-API-025 (/v1/sa/deals), 026 (/portal/modules), 027 (/portal/clients) and 028 (/v1/sa/partner-attributions). Five independent misses of the same two values is not plausible — one shared pagination validator, one fix should close all five. Confirm with BE.


#### PARTNER_API_COMMISSIONS_PAYOUTS_025
**Test Description:** A client payment on a won Referral client accrues ONE commission (rate × amount), which the SA then approves and marks paid. G5 Q16: a referral partner earns a percentage of each payment received for the first 12 months. The counterparts run in the same TC because they need the same won client: a repeated invoice (idempotent), a payment outside the 12-month window, a payment for a tenant with no won deal, and mark-paid before approval.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal` picks an EXISTING won deal of the fixed Referral partner (`test_members.referral.partner_id`) — nothing is created. A deal qualifies when it is `won` + `referral`; `provisioningState=resolved` with `wonTenantId` + `goLiveAt` (assign-tenant deals of other TCs carry no provisioningState); `commissionRate` stamped; won ≥ 24 h ago (never a deal another TC of the same run has just won); `goLiveAt` + 12 months still ≥ 30 days away; its tenant has no other WON deal (BE accrues nothing then — `accrual_multiple_won_deals`); no legacy one-shot commission row (no `invoiceId`). The newest qualifying deal is used; none → **BLOCKED in setup**. QA approver available.
**Test Steps:**
1. Simulate a 1,200 USD payment on the won client (`POST /v1/sa/admin/test-payment-event`, `amountMinorUnits=120000`, unique `invoiceId`).
   → Expected: 200.
2. One ACCRUED commission = rate × amount.
   → Expected: exactly 1 row for the invoice on the deal (`GET /v1/sa/commissions?dealId=`, polled ≤ 90 s): `status=accrued`, `currency=USD`, `basisCents=1200` (whole units, ADR 029), `rate` = the deal's stamped rate, `grossAmountCents = round(1200 × rate)`.
3. Re-send the same invoice, a payment dated `goLiveAt + 400 days`, a payment for a tenant with no won deal, then a control payment.
   → Expected: all four answer 200 (a 200 only proves the publish).
4. Only the control accrued; nothing else was written.
   → Expected: the control has 1 row (proof the earlier events were consumed); still exactly 1 row for the repeated invoice; 0 rows for the out-of-window payment; no row anywhere for the tenant with no won deal.
5. mark-paid before approval is refused.
   → Expected: `POST /v1/sa/commissions/{id}/mark-paid` → 400 (must be APPROVED).
6. The assigned approver approves the commission.
   → Expected: `PUT …/approval-config` (1 approver = QA approver), approver `POST …/approve` → 200/201; status `approved`.
7. mark-paid with a payment reference → paid.
   → Expected: 200/201; status `paid`; `paymentRef` stored.
**Teardown:** none — the deal is shared data. Each run leaves one PAID commission (invoice A) and one ACCRUED control commission on the chosen deal.
**Expected (overall):** one payment accrues exactly one commission at the stamped rate, and it moves accrued → approved → paid; invalid payments accrue nothing.
**Note:** PASSED 2026-11-05 (TC 2060325, run_20261105_140735) on existing deal 6ae9aad6… (tenant 000426, rate 0.12; 5 candidates of 344 WON deals), ~14 s. Setup re-scoped 2026-11-05 to an existing deal: a fresh win reached 'resolved' only ~20-28 min later (**BUG-API-060**), so the former mint-a-deal fixture always BLOCKED. Earlier: BLOCKED 2026-11-02/03 (TC 2060325) by **BUG-API-060**: the fixture's won deal stayed 'awaited' with no goLiveAt past its 120 s wait, so no payment was simulated. Built 2026-11-02 on the BE's temporary test tool (commit `141bee5`, 2026-10-16), first run pending the internal api-key. Not covered: refund clawback (the tool publishes only `payment.succeeded`) and the partner-portal view of the row (no partner login for a throwaway partner since invites mail an activation link).

#### PARTNER_API_COMMISSIONS_PAYOUTS_026
**Test Description:** An approver on the chain REJECTS a commission → `disputed` (the BE has no "rejected" status); anyone off the chain may not reject. The SA disputes an APPROVED commission → `disputed`; a second dispute → 409.
**Setup (precondition):** `SA_INTERNAL_API_KEY` set (BLOCKED otherwise). Fixture `won_referral_deal`: an EXISTING won Referral deal of the fixed Referral partner (same rules as _025; none → BLOCKED). Each commission below is accrued fresh by one simulated 1,200 USD payment (`POST /v1/sa/admin/test-payment-event`) and polled until its ACCRUED row appears. QA approver available. Two ACCRUED commissions.
**Test Steps:**
1. With a chain of the QA approver, another SA user may not reject.
   → Expected: approval-config (1 approver = QA approver); the SA user (not on the chain) rejects → 403; status stays `accrued`.
2. The approver rejects with a reason → DISPUTED.
   → Expected: 200/201; status `disputed`; `disputeReason` = the reason; the chain step reads `rejected`.
3. The other commission is approved → APPROVED.
   → Expected: approval-config + approver approve → 200/201; status `approved`.
4. The SA disputes the APPROVED commission → DISPUTED.
   → Expected: `POST /v1/sa/commissions/{id}/dispute` → 200/201; status `disputed`; `disputeReason` stored.
5. Disputing it again is a conflict.
   → Expected: 409.
**Teardown:** none — two DISPUTED commissions stay on the shared deal per run.
**Expected (overall):** only an approver on the chain can reject, and a rejected or SA-disputed commission ends DISPUTED.
**Note:** PASSED 2026-11-05 (TC 2060326, run_20261105_154435). Not covered: "reject without a chain → 400" — every commission is born with a 1-approver chain from the global approval rule (requiredApprovers=1, approver = the automation's SA user on 2026-11-05), so a chain-less commission cannot be set up; the first draft of step 1 rejected such a "no chain" row and got 201 because that SA user IS the default approver.

### API · PARTNER_ACCOUNT_MANAGEMENT

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_001
**Test Description:** Read-only contract check on GET /v1/sa/partners: returns 200 with the envelope (statusCode/data/total/message) and honours pagination.
**Setup (precondition):** authenticated SA client; request the first page with limit=5.
**Test Steps:**
1. GET /v1/sa/partners?page=1&limit=5.
   → Expected: request sent (HTTP 200 asserted in the client).
2. Verify the partner-list API contract.
   → Expected: statusCode 200; `data` is a list; `total` ≥ 0; `message` present; returned page size ≤ requested limit (5).
3. Verify data integrity + SA filtering (data-dependent).
   → Expected: each partner is a non-empty object with a unique id; WARN-skips if staging has 0 partners.
4. Verify SA isolation / no cross-partner leakage.
   → Expected: SA-scoped directory only; WARN-skips when no data (deep cross-partner audit applies once multi-partner data exists).
**Expected (overall):** Partner list returns a valid paginated envelope, SA-scoped.
**Note:** PASSED. Steps 3–4 are data-dependent (staging often has 0 seeded partners → WARN-skip); negative pagination counterpart is _011.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_002
**Test Description:** CRUD create on POST /v1/sa/partners with required name/email/type.
**Setup (precondition):** build a unique partner payload (name/email/type='channel'); cleanup (DELETE) is registered right after creation.
**Test Steps:**
1. POST /v1/sa/partners (create the partner).
   → Expected: request sent.
2. Verify the create-partner contract (accepted + persisted).
   → Expected: HTTP 201 (envelope statusCode 200); success message; server-assigned _id and a generated `code` (PAR-xxxxxx).
3. Verify the created record matches the request.
   → Expected: stored name/email/type == sent (no silent mutation).
4. Verify the new partner starts in 'pending' status.
   → Expected: status == 'pending' (awaits SA activation).
5. Verify the partner is retrievable (GET /v1/sa/partners/{id}).
   → Expected: same partner returned, still 'pending'.
**Teardown:** delete the created partner.
**Expected (overall):** Pending partner created, persisted, retrievable.
**Note:** PASSED. Negative (invalid fields) counterpart is _012; duplicate (same email) is _021.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_003
**Test Description:** State transition on POST /v1/sa/partners/{id}/approve: pending -> active with approval event.
**Setup (precondition):** SA creates a PENDING partner (assert it starts 'pending').
**Test Steps:**
1. POST /v1/sa/partners/{id}/approve.
   → Expected: request sent.
2. Verify the approve call is accepted.
   → Expected: HTTP 201 (envelope statusCode 200); success message; acts on the same partner id.
3. Verify status flipped to 'active' and the approval event is recorded.
   → Expected: status 'active'; approvedAt set; approvedBy present.
4. Verify the active status persisted (GET /v1/sa/partners/{id}).
   → Expected: fetched partner status 'active'.
**Teardown:** delete the partner.
**Expected (overall):** Pending partner approved to active with approval metadata; downstream activation-user is event-driven (out of scope). Negative/illegal-state counterpart is _013.
**Note:** PASSED.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_004
**Test Description:** Decline/suspend a partner via POST /v1/sa/partners/{id}/deactivate (the only partner action carrying a reason); reason is mandatory and audit-logged.
**Setup (precondition):** SA creates a PENDING partner; build a unique decline reason (findable in the audit log).
**Test Steps:**
1. Decline the partner WITH a reason.
   → Expected: accepted; status leaves pending/active (→ 'suspended').
2. Verify the decline reason is recorded in the audit log (GET /v1/sa/audit-logs, retry up to 3× for eventual consistency).
   → Expected: an audit entry contains the unique reason.
3. Enforce mandatory reason: decline three fresh partners with an absent / empty / whitespace-only reason.
   → Expected: each rejected with 400/422 (reason mandatory + non-empty).
**Teardown:** delete the created partners.
**Expected (overall):** Decline works, the reason is audit-logged, and a mandatory non-empty reason is enforced.
**Note:** PASSED. The plan calls this "PATCH decline"; BE exposes no dedicated decline endpoint, so POST /deactivate (carries the reason) is exercised. BE enforces the mandatory non-empty reason (was a known gap, fixed by BE). Negative-id counterpart is _014.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_005
**Test Description:** Tier change on POST /v1/sa/partners/{id}/upgrade-tier updates the stored tier AND emits a partner.tier.changed event (before/after) — the portal/analytics refresh signal. Covers both upgrade and downgrade.
**Setup (precondition):** SA creates a partner (assert tier defaults to 'registered').
**Test Steps:**
1. Upgrade through all tiers: registered→select→advanced→premier (three upgrade-tier calls, each with a reason).
   → Expected: each HTTP 200; stored tier becomes select, then advanced, then premier.
2. Verify the upgrade event is recorded with before/after + reason.
   → Expected: a partner.tier.changed event for advanced→premier (before='advanced', after='premier') carrying the change reason.
3. Downgrade premier→select emits an event.
   → Expected: HTTP 200, tier 'select'; a partner.tier.changed event records before='premier', after='select'.
4. Verify the final tier persisted (GET /v1/sa/partners/{id}).
   → Expected: fetched tier == 'select'.
**Teardown:** delete the partner.
**Expected (overall):** Tier changes (up and down) update the stored tier and publish a before/after event; portal/analytics refresh is a downstream consumer (out of scope).
**Note:** PASSED. Negative (invalid tier / same tier / bad id) counterpart is _015.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_006
**Test Description:** Reseller sell-price enforcement / data-minimization: a reseller sets its own price to the end client, and BlazeUp must NOT store that price. Registering a reseller deal with end-client pricing fields must not persist them.
**Setup (precondition):** SA creates a partner; pick a plan; build a RESELLER deal payload that injects end-client pricing fields (endClientPrice, sellPrice, resellerMarginCents — none defined on CreateDealDto).
**Test Steps:**
1. Register the reseller deal (with the end-client pricing fields).
   → Expected: accepted (HTTP 201, envelope statusCode 200) + server-assigned id; dealType == 'reseller'. The BE accepts + strips (does not reject).
2. Verify the create response stores NONE of the end-client-price fields.
   → Expected: endClientPrice / sellPrice / resellerMarginCents absent from the stored deal.
3. Verify a follow-up GET confirms the end-client price is not stored.
   → Expected: GET /v1/sa/deals/{id} returns none of those fields.
**Teardown:** delete the parent partner.
**Expected (overall):** The reseller's end-client price is not persisted (enforced / data-minimized) — the requirement is precisely that BlazeUp does NOT store it.
**Note:** PASSED. Confirmed the requirement "end-client price is not stored": CreateDealDto has no such field and the BE strips the unknown fields on register (accepts 201, drops them). Same enforcement mechanism as SECURITY_COMPLIANCE_002 (unknown fields stripped). This is the REGISTER-path check; the UPDATE/PATCH-path counterpart is the negative _016. Happy-path reseller register is DEAL_REGISTRATION_PIPELINE_002; idempotency N/A (duplicate register is _022).

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_007
**Note (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] This is a scheduled background JOB (quarterly tier recalculation), not an API endpoint. No manual-trigger endpoint exists in any service to invoke it on demand, so it cannot be exercised via API automation. Belongs to BE unit/integration tests (or needs a QA-only trigger endpoint). Note: manual tier change IS covered by _005 (POST /upgrade-tier); this TC is specifically the automated quarterly job. Confirm with BE whether a trigger endpoint can be exposed.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_008
**Note (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] Depends on the quarterly tier-calculation job (_007): the "downgrade grace quarter" rule (partner keeps current-tier benefits during the grace period) is applied by that scheduled job, not a callable endpoint. No API to set the clock/quarter or trigger the grace evaluation → not API-automatable. BE unit/integration test territory. Confirm with BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_009
**Note (BLOCKED):** [BLOCKED — NO API 2026-06-17] No endpoint or field for PSM (Partner Success Manager) allocation or ARR thresholds in any of the 11 service specs (only unrelated carryForwardPolicy in setting-api). The "$1.5M ARR → dedicated PSM" rule is a calculation not exposed via API → not automatable now. Confirm with product/BE where this logic lives (likely a job/internal calc).

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010
**Test Description:** Grant a certification (POST /v1/sa/partner-users/{userId}/certifications) = certification earned; emits partner.certification.granted.
**Setup (precondition):** The Sales fixed test member of `run_on` (no invite); any active sales_certified it still holds from an earlier run is revoked first; then the steps below.
**Test Steps:**
1. Grant the certification (sales_certified, score=95) — certification earned.
   → Expected: HTTP 200 (envelope statusCode 200); status 'active'; earnedAt + expiresAt set; certificationType echoed.
2. Verify the cert appears in the partner's certification list (GET /v1/sa/partners/{partnerId}/certifications).
   → Expected: the granted cert appears and belongs to the invited user.
3. Verify a 'partner.certification.granted' event is recorded (GET /v1/sa/audit-logs, retry up to 3×).
   → Expected: an event records the cert type for that user.
**Teardown:** nothing to delete — the member keeps its (revoked) cert records; the next run revokes any active one first.
**Expected (overall):** Certification earned, listed, and event published; tier re-evaluation is downstream (out of scope).
**Note:** PASSED 2026-11-03 (run_20261103_131129) on a fixed test member — the partner and the member are shared, so list checks match this member's own cert (other users hold the same type, and earlier runs leave revoked records). Until then each run invited a throwaway user. Earlier: PASSED. Negative (invalid input) counterpart is _020; re-grant duplicate is _022.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_011
**Test Description:** Negative counterpart of _001 (GET list): invalid pagination is validated by the BE and rejected with 4xx (never 5xx). All cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/partners with invalid pagination)
1. page=0 → **4xx** (rejected), never 5xx.
2. page=-1 → **4xx** (rejected), never 5xx.
3. limit=-5 → **4xx** (rejected), never 5xx.
4. limit=999999 (over max) → **4xx** (rejected), never 5xx.
5. page=abc (non-numeric) → **4xx** (rejected), never 5xx.
**Expected (overall):** Every invalid pagination param is rejected with 4xx and never crashes the endpoint (5xx).
**Note:** PASSED. BE returns 400 for all (page=0/-1 was previously an HTTP 500 crash — fixed by BE). Tightened from "never-5xx only" to assert 4xx now that BE validates.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_012
**Test Description:** Negative counterpart of _002 (create): every invalid/incomplete payload is rejected with 400 + a field-level error naming the offending field, and creates NO record. All cases run (failures collected).
**Test Steps:** (each case = one POST /v1/sa/partners with the field under test broken)
1. Missing name → **400**, error mentions "name", no record.
2. Missing email → **400**, error mentions "email", no record.
3. Missing type → **400**, error mentions "type", no record.
4. Malformed email ('not-an-email') → **400**, error mentions "email", no record.
5. Empty name ('') → **400**, error mentions "name", no record.
6. Invalid type enum ('foobar') → **400**, error mentions "type", no record.
**Expected (overall):** Every invalid create payload is rejected with 400, a field-level message, and no record persisted.
**Note:** PASSED.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_013
**Test Description:** Negative counterpart of _003 (approve): three illegal approve targets, each rejected with its own code + a clear message. All cases run (failures collected).
**Setup (precondition):** SA creates + approves a partner so it is already 'active' (target for the illegal-transition case).
**Test Steps:** (each case = one POST /v1/sa/partners/{id}/approve)
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → expected **404** Not Found, message "not found". **Currently FAILS** — BE returns 400.
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Already-active partner (illegal transition) → **400** 'cannot be approved' (409 Conflict would be more precise, but 400 is accepted).
**Teardown:** delete the partner.
**Expected (overall):** Non-existent id → 404; malformed id → 400; illegal transition → 400/409. Never 5xx.
**Note:** FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-012**). Gap (case 1): a well-formed non-existent partner id returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Cases 2 & 3 are correct. Confirm with BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_014
**Test Description:** Negative counterpart of _004 (deactivate): invalid id rejected with the correct code; a repeat deactivate is idempotent. All invalid-id cases run (failures collected).
**Test Steps:** (cases 1–2 = POST /v1/sa/partners/{id}/deactivate on a bad id)
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → expected **404** Not Found, message "not found". **Currently FAILS** — BE returns 400.
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Idempotency: create a partner, deactivate it, then deactivate again.
   → Expected: never 5xx; stays 'suspended' (idempotent no-op, currently 201).
**Teardown:** delete the created partners.
**Expected (overall):** Non-existent id → 404; malformed id → 400; repeat deactivate is an idempotent no-op (never 5xx).
**Note:** FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-013**). Gap (case 1): a well-formed non-existent partner id returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Case 2 and the idempotency observation are correct. Confirm with BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_015
**Test Description:** Negative counterpart of _005 (tier change): six invalid inputs, each rejected with its own code + a clear message (no event emitted). All cases run (failures collected).
**Setup (precondition):** SA creates a partner (tier 'registered') as the valid-id target.
**Test Steps:** (each case = one POST /v1/sa/partners/{id}/upgrade-tier)
1. Invalid tier enum ('silver') → **400** 'tier must be one of'.
2. Empty tier ('') → **400** 'tier must be one of'.
3. Missing tier (no field) → **400** 'tier must be one of'.
4. Same tier (already at 'registered') → **400** 'already at tier'.
5. Malformed id ('not-an-id') → **400** 'invalid id'.
6. Ghost id (well-formed but non-existent, 000000000000000000000000) → expected **404** Not Found, message "not found". **Currently FAILS** — BE returns 400.
**Teardown:** delete the partner.
**Expected (overall):** Validation / same-tier / malformed → 400; non-existent id → 404. Never 5xx.
**Note:** FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-014**). Gap (case 6): a well-formed non-existent partner id returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Cases 1–5 are correct. Confirm with BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_016
**Test Description:** Negative counterpart of _006 (same enforcement — BlazeUp does not store the reseller's end-client price) via the UPDATE/PATCH entry point: the end-client price cannot be SET on an open reseller deal.
**Setup (precondition):** SA creates a partner; pick a plan; register a RESELLER deal (open / editable).
**Test Steps:**
1. Update the deal with a valid editable field (notes) + end-client price fields (PATCH /v1/sa/deals/{id}).
   → Expected: HTTP 200; the valid field (notes) is applied; endClientPrice/sellPrice/resellerMarginCents are stripped (not persisted).
2. Update with ONLY end-client price fields (no editable field).
   → Expected: HTTP 400 "No editable fields provided" — the end-client price is not a recognized editable field.
3. Verify via GET.
   → Expected: the notes update persisted; no end-client price fields stored.
**Teardown:** delete the parent partner.
**Expected (overall):** The reseller's end-client price cannot be set via update — stripped when mixed with a valid field, rejected (400) when sent alone. Never persisted.
**Note:** PASSED. Negative/update-path counterpart of _006 (register path). UpdateDealDto's editable whitelist (dealType/prospectEmail/prospectPhone/estimatedAcvCents/planId/expectedCloseDate/notes/wonTenantId) has no end-client price field, so it is stripped or the update is rejected.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_017
**Note (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] This is a scheduled background JOB (quarterly tier recalculation), not an API endpoint. No manual-trigger endpoint exists in any service to invoke it on demand, so it cannot be exercised via API automation. Belongs to BE unit/integration tests (or needs a QA-only trigger endpoint). Note: manual tier change IS covered by _005 (POST /upgrade-tier); this TC is specifically the automated quarterly job. Confirm with BE whether a trigger endpoint can be exposed.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_018
**Note (BLOCKED):** [BLOCKED — NO API TRIGGER 2026-06-17] Depends on the quarterly tier-calculation job (_007): the "downgrade grace quarter" rule (partner keeps current-tier benefits during the grace period) is applied by that scheduled job, not a callable endpoint. No API to set the clock/quarter or trigger the grace evaluation → not API-automatable. BE unit/integration test territory. Confirm with BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_019
**Note (BLOCKED):** [BLOCKED — NO API 2026-06-17] No endpoint or field for PSM (Partner Success Manager) allocation or ARR thresholds in any of the 11 service specs (only unrelated carryForwardPolicy in setting-api). The "$1.5M ARR → dedicated PSM" rule is a calculation not exposed via API → not automatable now. Confirm with product/BE where this logic lives (likely a job/internal calc).

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_020
**Test Description:** Negative counterpart of _010 (grant certification): four invalid inputs, each rejected with its own code + a clear message. All cases run (failures collected).
**Setup (precondition):** The Sales fixed test member of `run_on` (no invite); any active sales_certified it still holds from an earlier run is revoked first; then the steps below.
**Test Steps:** (each case = one POST /v1/sa/partner-users/{userId}/certifications)
1. Invalid cert type ('ninja') → **400** 'certificationType must be one of'.
2. Missing cert type → **400** 'certificationType must be one of'.
3. Malformed userId ('not-an-id') → **400** 'invalid id'.
4. Ghost userId (well-formed but non-existent, 000000000000000000000000) → expected **404** Not Found, message "not found". **Currently FAILS** — BE returns 400 ("User 000… not found").
**Teardown:** nothing to delete — the member keeps its (revoked) cert records; the next run revokes any active one first.
**Expected (overall):** Validation / malformed → 400; non-existent userId → 404. Never 5xx.
**Note:** PASSED 2026-11-03 (run_20261103_131129) on a fixed test member — the partner and the member are shared, so list checks match this member's own cert (other users hold the same type, and earlier runs leave revoked records). Until then each run invited a throwaway user. Earlier: FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-015**). Gap (case 4): a well-formed non-existent userId returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Cases 1–3 are correct. Confirm with BE.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_021
**Test Description:** Idempotency/duplicate counterpart of _002 (create): creating a partner with the same email twice is rejected (no second account).
**Setup (precondition):** SA creates a partner with a unique email (the payload is reused for the duplicate attempt).
**Test Steps:**
1. Re-create with the SAME email → 400 duplicate.
   → Expected: HTTP 400, message contains "already exists".
2. Verify no second account was created (inspect the rejected response body).
   → Expected: no new partner id (or same id) — no duplicate account.
**Teardown:** delete the created partner.
**Expected (overall):** Same-email duplicate is a hard 400 reject; no duplicate partner account.
**Note:** PASSED.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_022
**Test Description:** Idempotency/duplicate counterpart of _010 (certification earned): re-granting the same certification type to the same user must not leave two ACTIVE certs of that type. Designed behaviour (confirmed by BE 2026-10-01) = **renewal**: the current active cert is revoked (`revokeReason=superseded_by_renewal`) and one new active cert is created.
**Setup (precondition):** The Sales fixed test member of `run_on` (no invite); any active sales_certified it still holds from an earlier run is revoked first; then the steps below.
**Test Steps:**
1. Grant 'sales_certified' (first time, score 90).
   → Expected: cert 'active'.
2. Re-grant the SAME certification type (score 95).
   → Expected: a defined outcome — renew (2xx) or reject (409). Live: **201** (renewal).
3. List the partner's certifications.
   → Expected: exactly **1 ACTIVE** 'sales_certified' cert. On the renewal path: the active one is the new cert (score 95) and the first cert is `revoked` with `revokeReason = superseded_by_renewal` (2 records of the type in total: 1 revoked + 1 active).
**Teardown:** nothing to delete — the member keeps its (revoked) cert records; the next run revokes any active one first.
**Expected (overall):** Re-grant never leaves a duplicate active cert; a renewal supersedes the old cert.
**Note:** PASSED 2026-11-04 (TC 2060122) after step 3 reads EVERY page of the certification list: it is oldest-first and the fixed member had 31 certs, so the new active one sat past page 1 (20 rows) and the TC read 0 active on 2026-11-03 — a test gap, not a product one. PASSED 2026-11-03 (run_20261103_131129) on a fixed test member — the partner and the member are shared, so list checks match this member's own cert (other users hold the same type, and earlier runs leave revoked records). Until then each run invited a throwaway user. Earlier: PASSED — verified 2026-10-01 (TC 2060122). **BUG-API-001 closed as not-a-bug (works as designed).** Until 2026-10-01 step 3 counted ALL records of the type regardless of status, so the revoked + new active pair read as a "duplicate" — a false positive in the test. Step 3 now counts only `active` certs and asserts the renewal trail; `be_gap` removed.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_023
**Test Description:** SA updates a partner: PATCH /sa-partners-api/v1/sa/partners/{id} stores every field UpdatePartnerDto accepts, proven by reading the partner back rather than trusting the write response.
**Setup (precondition):** A partner exists — created through the `seeded_partner` fixture so the DELETE is registered before any assert.
**Test Steps:**
1. PATCH the partner with 6 fields (name, legalName, website, taxId, internalNotes, type).
   → Expected: HTTP 200; the response `_id` is the partner asked for.
2. GET the partner back.
   → Expected: all 6 fields hold exactly what was sent; `type` is within the enum (channel|referral|msp|system_integrator).
3. Verify the record is well-formed.
   → Expected: _id/code/email/status/tier present; no password/token/secret/credential key.
4. Repeat the identical PATCH.
   → Expected: idempotent — an update, not a create, so the record is unchanged.
**Teardown:** the fixture deletes the partner.
**Expected (overall):** every declared field persists, and repeating the same update changes nothing.
**Note:** PASSED. Read-back is the point: asserting only the PATCH response would pass even if nothing were stored.

#### PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_024
**Test Description:** Negative counterpart of _023: a ghost id, a malformed id, an enum outside the spec, an empty body, and fields UpdatePartnerDto does not expose.
**Setup (precondition):** A partner exists (`seeded_partner`), left PENDING — its status is what step 5 checks.
**Test Steps:**
1. PATCH a ghost id, then a malformed id.
   → Expected: refused on both. Self-proving — this endpoint is the one that must report it.
2. PATCH type='wizard'.
   → Expected: HTTP 400 whose body lists every allowed value.
3. PATCH an empty body.
   → Expected: a no-op, not an error — UpdatePartnerDto declares no required field.
4. PATCH `_id`, `code` and `status` one at a time (each is absent from the DTO).
   → Expected: each is ignored or refused with a 4xx; never a 5xx, and never written.
**Teardown:** the fixture deletes the partner.
**Expected (overall):** every invalid update is refused, and no identifier or lifecycle field is writable through PATCH.
**Note:** FAILED by design at step 4 — **BUG-API-024**, three distinct defects. (a) `_id` answers **HTTP 500** and the body leaks the storage engine's own text: *"Plan executor error during findAndModify :: caused by :: Performing an update on the path '_id' would modify the immutable field '_id'"*. (b) `code` is silently **written** — the partner's business code can be overwritten. (c) `status` is silently **written**, moving a PENDING partner straight to `active` without `POST /partners/{id}/approve`, which would skip the 3-stage FSM in PRD §12.1 B3 (SA Review → Legal Countersign → SA Final Approval). Steps 1–3 all pass. **(c) needs BE confirmation** — it may be an intentional SA override rather than a bypass; (a) and (b) are defects either way.

### API · PARTNER_USERS

#### PARTNER_API_PARTNER_USERS_001
**Test Description:** SA lists portal users for a partner: GET /sa-partners-api/v1/sa/partner-users?partnerId= returns the user list with roles.
**Setup (precondition):** The fixed test member's partner (`run_on`) — no invite; the member is the known row to look for.
**Test Steps:**
1. GET partner-users filtered by partnerId (limit=20).
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}.
2. Verify the fixed test member appears with role + status, and the list is scoped.
   → Expected: the user is present with role + status + email; every row's partnerId == the requested partner.
3. Verify no sensitive field is leaked.
   → Expected: no password/token/secret/tempPassword key in any list row (invite carries tempPassword; the list must not).
**Teardown:** nothing to delete (read-only on the fixed admin session).
**Expected (overall):** Partner-scoped user list with roles/status, no credential leak.
**Note:** PASSED 2026-11-03 (run_20261103_105621). Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED. Negative (invalid pagination/filter) counterpart is _011.

#### PARTNER_API_PARTNER_USERS_002
**Test Description:** SA invites a partner-portal user: POST /sa-partners-api/v1/sa/partner-users creates the user with a role.
**Setup (precondition):** SA creates a partner and the QA approver approves it (members join only an active partner); build an invite payload (partnerId + email + firstName + lastName + role='sales').
**Test Steps:**
1. Invite the portal user.
   → Expected: HTTP 201 (envelope statusCode 200); server-assigned userId.
2. Verify every submitted field is stored (no silent mutation).
   → Expected: partnerId/email/firstName/lastName/role echoed as sent.
3. User is pending activation, the link is mailed, no password.
   → Expected: status 'pending_activation'; activationEmailSent true; invitationExpiresAt set; no tempPassword.
4. Verify the user is retrievable in the partner's list.
   → Expected: the user appears in GET partner-users?partnerId.
**Teardown:** delete the parent partner.
**Expected (overall):** Invite creates a partner-portal user with the chosen role, pending until it activates from the mail.
**Note:** PASS 2026-11-30 (TC 2060702, run_20261130_164718). **Flow change 2026-11-02 (KYB/KYC onboarding, dev):** create partner (pending) → notification mail → SA approval (active) → members can be invited only now (inviting into a pending partner = 409) → each member is `pending_activation` and activates from the emailed one-time link (72 h). The token is in the mailbox only, so a fresh member's first login is a MANUAL test; the setup now approves the partner first. The plan's "email sent + PENDING user" model is what the BE does now (until 2026-10-29 it created an ACTIVE user + tempPassword). Negative (invalid fields) counterpart is _012; duplicate (same email) is _013.

#### PARTNER_API_PARTNER_USERS_003
**Test Description:** SA resets a partner-portal user's password: POST /sa-partners-api/v1/sa/partner-users/{userId}/reset-password issues a fresh credential.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. Reset the user's password.
   → Expected: HTTP 200; confirm message; response references the same userId.
2. Verify a fresh credential is issued.
   → Expected: a new tempPassword, different from the invite one.
3. Verify reset is repeatable (mutating action, not one-shot).
   → Expected: a second reset also returns 200.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** Reset issues a fresh hand-off credential and is a repeatable mutating action.
**Note:** PASS 2026-11-30 (TC 2060703, run_20261130_164718). PASSED 2026-11-03 (run_20261103_105621) on a fixed test member. The fresh credential is compared with the temp password the member's own reset just issued. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: BLOCKED since 2026-11-02 — a reset needs an ACTIVATED user (a pending one answers 409 "Use Resend invitation"), and activation is by the emailed link (manual). Earlier: PASSED. TC↔BE: plan says "reset LINK sent", but BE returns a new tempPassword (temp-password model) — confirm with BE. Idempotency: reset is not a create — repeating it is valid, so no duplicate-create TC. Negative (invalid id) counterpart is _014.

#### PARTNER_API_PARTNER_USERS_011
**Test Description:** Negative counterpart of _001 (list partner-users): invalid pagination/filter handled with the correct code — validated cases 4xx, a ghost filter 200-empty, lenient params default gracefully — never 5xx. All cases run (failures collected).
**Test Steps:** (each = one GET /v1/sa/partner-users with the param under test)
1. page=0 → **400** 'skip must be a non-negative integer'.
2. page=-1 → **400** 'skip must be a non-negative integer'.
3. limit over max (999999) → **400** 'limit must not exceed 100'.
4. Malformed partnerId ('not-an-id') → **400** 'partnerId must be a mongodb id'.
5. Ghost partnerId (well-formed but non-existent, used as a FILTER) → **200** with an empty list (a filter that matches nothing, not a 404).
6. Lenient params (limit=0 / non-numeric page / unknown sort) → **200** (silently defaulted), must still never 5xx.
**Expected (overall):** Validated invalid input → 4xx; a ghost filter → 200-empty; lenient params default gracefully; never 5xx.
**Note:** PASSED. WEAK-VALIDATION note to confirm with BE: unlike the audit-log list (which 400s these), limit=0 / non-numeric page / unknown sort are silently defaulted (200) instead of rejected. (Ghost partnerId here is a query FILTER → 200-empty is correct, distinct from a ghost PATH id → 404.)

#### PARTNER_API_PARTNER_USERS_012
**Test Description:** Negative counterpart of _002 (invite): eight invalid/incomplete payloads, each rejected with 400 + a descriptive message. All cases run (failures collected).
**Setup (precondition):** SA creates a partner (valid baseline invite payload, role='admin').
**Test Steps:** (each case = one POST /v1/sa/partner-users with the field under test broken)
1. Missing email → **400** 'email must be an email'.
2. Missing firstName → **400** message mentions "firstname".
3. Missing lastName → **400** message mentions "lastname".
4. Missing partnerId → **400** 'partnerId must be a mongodb id'.
5. Invalid role enum ('bogus') → **400** 'role must be one of'.
6. Invalid email ('not-an-email') → **400** 'email must be an email'.
7. Ghost partnerId (well-formed but non-existent, sent as a BODY FK) → **400** 'Partner … not found'.
8. Malformed partnerId ('not-an-id') → **400** 'mongodb id'.
**Teardown:** delete the parent partner.
**Expected (overall):** Every invalid invite payload is rejected with 400 + a field/clear message; no user created.
**Note:** PASSED. Case 7 (ghost partnerId) is a BODY foreign-key reference, so 400 is accepted (unlike a ghost PATH id → 404); it is self-proving (endpoint returns "Partner … not found").

#### PARTNER_API_PARTNER_USERS_013
**Test Description:** Idempotency/duplicate counterpart of _002 (invite): inviting the same email twice must not create a duplicate user.
**Setup (precondition):** SA creates a partner + invites a user (email E); the same payload is reused for the re-invite.
**Test Steps:**
1. Re-invite the SAME email E.
   → Expected: a defined outcome — reject (409) OR idempotent (no new user).
2. Verify the partner does NOT end up with a duplicate-email user (list the partner's users).
   → Expected: exactly 1 user for email E.
**Teardown:** delete the parent partner.
**Expected (overall):** Re-invite must not create a duplicate-email user (email is the login identity).
**Note:** PASSED — verified 2026-07-23. BE fixed the duplicate-invite gap: re-inviting the same email no longer creates a second user (list shows exactly 1). `be_gap` marker removed 2026-08-10 — this TC is back inside the merge gate, and its Bug_Tracker entry is Closed.

#### PARTNER_API_PARTNER_USERS_014
**Test Description:** Negative counterpart of _003 (reset password): invalid id is rejected with the correct code (never 5xx). Self-proving; all cases run (failures collected).
**Test Steps:** (each case = one POST /v1/sa/partner-users/{userId}/reset-password)
1. Ghost userId (well-formed but non-existent, 000000000000000000000000) → expected **404** Not Found, message "not found". **Currently FAILS** — BE returns 400 ("User 000… not found").
2. Malformed userId ('not-an-id') → **400** Bad Request, message "invalid id".
**Expected (overall):** Non-existent userId → 404; malformed userId → 400; never 5xx.
**Note:** FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-016**). Gap (case 1): a well-formed non-existent userId returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Case 2 is correct. Confirm with BE.
#### PARTNER_API_PARTNER_USERS_015
**Test Description:** SA clears a partner user's lockouts (POST /sa-partners-api/v1/sa/partner-users/{userId}/unlock), proven by effect end to end rather than by status code.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. Log in as the test member with its current (temp) password.
   -> Expected: HTTP 200 — otherwise the fixture is broken, not the endpoint.
2. Send wrong passwords repeatedly until the account locks (cap 8 attempts).
   -> Expected: the account locks; the TC records how many attempts it took rather than assuming a number.
3. Try the CORRECT password while locked.
   -> Expected: refused — a lockout that lets the right password through is cosmetic.
4. SA calls unlock.
   -> Expected: HTTP 200, `data.userId` is the user asked about, and a `message` is present.
5. Log in again with the correct password.
   -> Expected: HTTP 200.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** unlock actually clears the lockout, not merely reports success.
**Note:** PASSED 2026-11-03 (run_20261103_105621) on a fixed test member. A lock a failed run leaves behind is cleared by the next test's reset. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED, locked at 4 consecutive wrong attempts (30-minute window). The status code proves nothing on this endpoint — measured 2026-09-24, unlock answers 200 even on a user who is not locked — which is exactly why step 5 exists. The threshold is DISCOVERED at run time, not pinned: it is unspecified in §9.1 and §5.1 (raised as OQ-28), so hard-coding 4 would turn a legitimate policy change into a red test, while as written the TC only goes red if the account stops locking at all.

#### PARTNER_API_PARTNER_USERS_016
**Test Description:** Negative counterpart of _015: a user id that does not exist, one that is not an id at all, and the repeat call.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. Unlock a well-formed user id that does not exist.
   -> Expected: a 4xx naming the user — a silent success on an id that cannot exist hides typos from the SA operator.
2. Unlock 'not-an-id'.
   -> Expected: HTTP 400.
3. Unlock a user who is NOT locked, twice in a row, then log in as that user.
   -> Expected: both calls answer the same code (measured: 200), and the user can still log in afterwards.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** invalid targets are refused and a redundant unlock is harmless.
**Note:** PASSED 2026-11-03 (run_20261103_105621) on a fixed test member. A lock a failed run leaves behind is cleared by the next test's reset. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED. Unlock is a mutating ACTION, not a create, so rule 8's 409-or-idempotent formula does not apply blindly — the real question is what the BE intends when there is nothing to clear, and the measured answer is a 200 no-op. Step 3 asserts that, plus the property that matters more than the code: after two redundant unlocks the account still works, so a no-op unlock does not damage an account that needed no change.

#### PARTNER_API_PARTNER_USERS_017
**Test Description:** The lock has to actually lock. Before the v26 auth hardening a revoked user kept working until its access token expired, so disabling someone left them up to 15 minutes of continued access to commissions and bank details. Now the NEXT request must fail. This walks the whole lifecycle on the SA surface: disable (with the mandatory audited reason) → the live session is refused → enable → the user is active again but is NOT signed back in, so the dead token stays dead and only a fresh login works.
**Setup (precondition):** A fixed test member (config `test_members`, partner `run_on`), reset by SA first (enable → unlock → reset password, which returns a temp password) and signed in — no invite.
**Test Steps:**
1. Setup: a fixed test member, logged in.
   → Expected: the portal session works before anything is disabled.
2. Disable with the mandatory reason → 200 + status suspended.
   → Expected: HTTP 200 and the user reads `status: "suspended"`.
3. The live session is refused on its NEXT request.
   → Expected: the already-issued token answers **401** — not after the token expires, immediately.
4. Enable → 200 + the user is active again.
   → Expected: HTTP 200 and the status is no longer `suspended`.
5. Enabling does NOT sign the user back in.
   → Expected: the token killed by the disable stays 401, while a fresh login for the org still succeeds — enabling restores the ACCOUNT, not the session.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** An SA disable locks immediately; the matching enable restores the account only.
**Note:** PASSED 2026-11-03 (run_20261103_105621) on a fixed test member. The member is non-admin, so disabling it never leaves the org without an admin; the fresh login after enable is the member's own. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED (2026-10-16). Measured: `status` flips to `suspended`, the live session answers 401 "Partner session is no longer valid", and re-enabling leaves the old token dead.

#### PARTNER_API_PARTNER_USERS_018
**Test Description:** Negative counterpart of _017. The audited reason is the point of the route — a lock with no written justification is not auditable — so every way of omitting it must be refused. The id cases carry a second property: a ghost id and a malformed id must be refused IDENTICALLY, or the route becomes a way to discover which user ids exist. All cases run and failures are collected.
**Setup (precondition):** An active partner with one INVITED user (`status: pending_activation`, asserted in step 1).
**Test Steps:**
1. Setup: an active partner + an invited user.
   → Expected: the invite returns a userId whose status is `invited`.
2. A disable with no usable reason is refused.
   → Expected: a missing `reason`, an empty one and one over 2,000 characters each answer 400.
3. A ghost and a malformed userId are refused identically.
   → Expected: both answer the same 4xx (measured: 404), never 200 and never 5xx.
4. An INVITED user cannot be enabled into existence.
   → Expected: enabling a user whose invite was never accepted answers **409** (BE guide §1.4).
**Teardown:** Delete the partner.
**Expected (overall):** Every invalid disable/enable attempt is refused with the correct code.
**Note:** PASSED 2026-11-03 (run_20261103_105621). BUG-API-052 CLOSED — NOT A BUG: it was raised on a false premise (until 2026-10-29 an invite created an ACTIVE user, so enabling it with 200 was correct). Since the activation-link flow the invitee is `pending_activation` and enable answers 409 as documented. Step 1 now asserts that status. `be_gap` marker removed. Earlier: Steps 2 and 3 PASS exactly as documented (400 for every unusable reason; a uniform 404 for both bad ids). Step 4 found that **enabling an INVITED user answers 200, not the documented 409** — an invite that was never accepted is flipped to active, so a user who never completed onboarding is counted as an enabled member. Logged as **BUG-API-052** (Major / P2) on 2026-10-20, re-measured unchanged in run_20261020_144710.

### API · TERRITORIES

#### PARTNER_API_TERRITORIES_001
**Test Description:** SA assigns a territory to a partner: POST /sa-partners-api/v1/sa/territories saves it with effective dates.
**Setup (precondition):** SA creates a partner; build a territory payload (partnerId + label + countries=[US,CA] + exclusivityType='preferred' + effective dates).
**Test Steps:**
1. Assign the territory.
   → Expected: HTTP 201 (envelope statusCode 200/201); server-assigned id; confirm message.
2. Verify every submitted field is stored (incl. effective dates).
   → Expected: partnerId/label/countries/exclusivityType echoed; exclusivityStartDate/EndDate preserved.
3. Verify retrievable via GET by id.
   → Expected: same territory returned.
**Teardown:** delete the territory + the parent partner.
**Expected (overall):** Territory assignment persisted with fields + effective dates, retrievable by id.
**Note:** PASSED. exclusivityType ∈ exclusive/preferred/open; countries are ISO 3166-1 alpha-2. Negative (invalid fields) counterpart is _011; exclusive-conflict is _012.

#### PARTNER_API_TERRITORIES_002
**Test Description:** SA lists territories with filters: GET /sa-partners-api/v1/sa/territories (paginated, scoped, filterable).
**Setup (precondition):** SA creates a partner + assigns one territory (countries=[US], exclusivityType='preferred').
**Test Steps:**
1. GET territories filtered by partnerId (limit=20).
   → Expected: HTTP 200; envelope {statusCode, data[], total} (no message field for this list).
2. Verify the assigned territory appears, scoped, with schema.
   → Expected: present with label/countries/exclusivityType; every row's partnerId == the requested partner.
3. Filter by exclusivityType=preferred.
   → Expected: only 'preferred' rows returned.
**Teardown:** delete the territory + the parent partner.
**Expected (overall):** Partner-scoped territory list, well-formed and filterable.
**Note:** PASSED. Territory list envelope has no `message` field (unlike other lists). Negative (invalid filter/pagination) counterpart is _013.

#### PARTNER_API_TERRITORIES_003
**Test Description:** SA retrieves a single territory by id: GET /sa-partners-api/v1/sa/territories/{id}.
**Setup (precondition):** SA creates a partner + assigns one territory (countries=[US]); capture its id.
**Test Steps:**
1. GET the territory by id.
   → Expected: HTTP 200; id matches; partnerId/label/countries/exclusivityType present.
**Teardown:** delete the territory + the parent partner.
**Expected (overall):** Get-by-id returns the full territory.
**Note:** PASSED. Negative (invalid id) counterpart is _014.

#### PARTNER_API_TERRITORIES_004
**Test Description:** SA removes a territory assignment: DELETE /sa-partners-api/v1/sa/territories/{id}.
**Setup (precondition):** SA creates a partner + assigns one territory (countries=[US]); capture its id.
**Test Steps:**
1. Delete the territory.
   → Expected: HTTP 200/204 (delete succeeds).
2. Verify the territory is no longer retrievable (GET by id).
   → Expected: GET returns 4xx not-found.
**Teardown:** delete the parent partner.
**Expected (overall):** Delete removes the territory; it is no longer retrievable.
**Note:** PASSED. Negative (invalid/already-removed) counterpart is _015.

#### PARTNER_API_TERRITORIES_011
**Test Description:** Negative counterpart of _001 (assign): eight invalid/incomplete payloads, each rejected with 400 + a descriptive message. All cases run (failures collected).
**Setup (precondition):** SA creates a partner (valid baseline territory payload).
**Test Steps:** (each case = one POST /v1/sa/territories with the field under test broken)
1. Missing partnerId → **400** 'partnerId must be a mongodb id'.
2. Missing label → **400** message mentions "label".
3. Missing countries → **400** message mentions "countries".
4. Invalid exclusivityType ('bogus') → **400** 'exclusivityType must be one of'.
5. Invalid country code ('ZZ') → **400** message mentions "iso31661".
6. Bad start date ('31-12-2026') → **400** 'iso 8601'.
7. Ghost partnerId (well-formed but non-existent, sent as a BODY FK) → **400** 'Partner … not found'.
8. Malformed partnerId ('not-an-id') → **400** 'mongodb id'.
**Teardown:** delete the parent partner.
**Expected (overall):** Every invalid assign is rejected with 400 + a field/clear message; no territory created.
**Note:** PASSED. Case 7 (ghost partnerId) is a BODY foreign-key reference, so 400 is accepted (unlike a ghost PATH id → 404); self-proving.

#### PARTNER_API_TERRITORIES_012
**Test Description:** Exclusive territory conflict (duplicate/conflict counterpart of _001): a 2nd partner cannot take a country already held exclusively.
**Setup (precondition):** SA creates two partners (p1, p2); pick an uncommon country code (IS) to minimise collisions.
**Test Steps:**
1. Partner 1 takes an EXCLUSIVE territory on the country.
   → Expected: HTTP 201, territory created (country was free).
2. Partner 2 assigns an EXCLUSIVE territory on the SAME country.
   → Expected: 4xx; message contains "exclusive" + "conflict".
3. Verify no territory was created for partner 2 (inspect the rejected response).
   → Expected: no territory id in the body.
**Teardown:** delete the territory + both partners.
**Expected (overall):** Cross-partner exclusive overlap is rejected; same-partner overlap is allowed by design.
**Note:** PASSED. BE enforces exclusive cross-partner conflict.

#### PARTNER_API_TERRITORIES_013
**Test Description:** Negative counterpart of _002 (list): five invalid filter/pagination inputs, each rejected with 400 + a clear message (this endpoint validates strictly — no lenient defaulting; never 5xx). All cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/territories with an invalid query)
1. Bad exclusivityType ('bogus') → **400** 'exclusivityType must be one of'.
2. Bad country ('ZZ') → **400** message mentions "iso31661".
3. limit over max (999999) → **400** 'must not exceed'.
4. page=0 → **400** 'non-negative'.
5. Malformed partnerId ('not-an-id') → **400** 'mongodb id'.
**Expected (overall):** Every invalid filter/pagination rejected with 400; never 5xx.
**Note:** PASSED. This endpoint validates strictly (no lenient defaulting, unlike partner-users list _011).

#### PARTNER_API_TERRITORIES_014
**Test Description:** Negative counterpart of _003 (get by id): invalid id rejected with the correct code (never 5xx). Self-proving; all cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/territories/{id})
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → expected **404** Not Found, message "not found". **Currently FAILS** — BE returns 400 ("Territory 000… not found").
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
**Expected (overall):** Non-existent id → 404; malformed id → 400; never 5xx.
**Note:** FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-017**). Gap (case 1): a well-formed non-existent id returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Case 2 is correct. Confirm with BE.

#### PARTNER_API_TERRITORIES_015
**Test Description:** Negative counterpart of _004 (delete): invalid/already-removed rejected with the correct code. All cases run (failures collected).
**Setup (precondition):** SA creates a partner + assigns one territory (target for the already-removed case).
**Test Steps:** (each case = one DELETE /v1/sa/territories/{id})
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → expected **404** Not Found, message "not found". **Currently FAILS** — BE returns 400.
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
3. Already-removed territory (delete it, then delete again) → expected **404** Not Found (target no longer exists). **Currently FAILS** — BE returns 400 ("Territory … not found").
**Teardown:** delete the parent partner.
**Expected (overall):** Non-existent / already-removed target → 404; malformed id → 400. (Already-removed documents delete's repeat behavior; mutating action, not a duplicate-create.)
**Note:** FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-018**). Gap (cases 1 & 3): a not-found target returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Case 2 (malformed) is correct. Confirm with BE.
#### PARTNER_API_TERRITORIES_005
**Test Description:** Idempotency of assign (rule 8): POSTing the same territory (same partner + label + countries) twice must answer 409 or return the first record — never create a duplicate.
**Setup (precondition):** A throwaway partner; one `make_territory` payload (preferred, IS).
**Test Steps:**
1. POST the territory.
   → Expected: 201.
2. POST the identical payload again.
   → Expected: 409, or 2xx with the first `_id`.
3. List the partner's territories.
   → Expected: the label exists once.
**Expected (overall):** a repeated assignment creates no duplicate.
**Note:** FAILED 2026-11-04 (TC 2060405, **BUG-API-061**): the second POST answers 201 with a new `_id` — two identical records. Confirm with BE.
#### PARTNER_API_TERRITORIES_006
**Test Description:** PREFERRED is not exclusive: two partners can hold the same country as preferred (PRD §5.4 "Preferred: multiple partners may operate in this space"). Positive counterpart of _012.
**Setup (precondition):** Two throwaway partners; a rule country nobody holds exclusively.
**Test Steps:**
1. Assign the country as preferred to partner 1, then partner 2.
   → Expected: 201 both.
2. `GET /sa/territories?country=<c>&exclusivityType=preferred`.
   → Expected: both partners listed.
**Expected (overall):** preferred territories can be shared.
**Note:** PASSED 2026-11-04 (TC 2060406).
#### PARTNER_API_TERRITORIES_007
**Test Description:** Exclusivity covers a country + vertical pair (PRD §5.4 "region/vertical combination", example "Exclusive (HR vertical)"): partner 2 is refused the same country for the same vertical, but may take it for another vertical.
**Setup (precondition):** Two throwaway partners; partner 1 holds a free rule country exclusively for `hr`.
**Test Steps:**
1. Partner 2: exclusive, same country, `hr`.
   → Expected: 400 "Exclusive territory conflict".
2. Partner 2: exclusive, same country, `payroll`.
   → Expected: 201.
**Expected (overall):** exclusivity is scoped to the vertical.
**Note:** FAILED 2026-11-04 (TC 2060407, **BUG-API-062**): step 2 answers 400 "Exclusive territory conflict" — the BE treats exclusivity per country and ignores verticals. Confirm with BE which reading is intended.
#### PARTNER_API_TERRITORIES_008
**Test Description:** An expired exclusive territory no longer blocks the country: partner 1 held it exclusively 2025-01-01 → 2025-06-30; partner 2 can take it exclusively now (data model `effectiveFrom / effectiveTo`).
**Setup (precondition):** Two throwaway partners; partner 1's expired exclusive on a free rule country.
**Test Steps:**
1. Partner 2: exclusive on the same country, no dates.
   → Expected: 201.
**Expected (overall):** exclusivity ends with its window.
**Note:** FAILED 2026-11-04 (TC 2060408, **BUG-API-063**): 400 "Exclusive territory conflict" — the end date is not taken into account. Confirm with BE.
#### PARTNER_API_TERRITORIES_009
**Test Description:** `GET /partner/portal/territories` returns only the calling partner's territories.
**Setup (precondition):** The fixed Referral partner (`referral_portal`) and a throwaway partner each get a preferred territory on IS (removed afterwards).
**Test Steps:**
1. The Referral partner lists its territories.
   → Expected: its own label listed; the other partner's label absent; every `partnerId` is its own.
**Expected (overall):** territories are isolated per partner on the portal.
**Note:** PASSED 2026-11-04 (TC 2060409).
#### PARTNER_API_TERRITORIES_010
**Test Description:** Assigning and removing a territory are audited (PRD §12): rows `partner.territory.assigned` / `partner.territory.removed`, category `SA_AUDIT_PARTNER`, resource `partner_territory` <id>, actor = the SA user.
**Setup (precondition):** A throwaway partner.
**Test Steps:**
1. Assign a territory, then delete it.
   → Expected: 201, then 2xx.
2. `GET /sa/audit-logs?search=<label>` (polled ≤ 60 s) for `partner.territory.assigned`.
   → Expected: ≥ 1 row; category SA_AUDIT_PARTNER; resource.type partner_territory, resource.id = the territory; actor = the SA user; `after.countries` ["IS"].
3. The same for `partner.territory.removed`.
   → Expected: ≥ 1 row with the same category / resource / actor.
**Expected (overall):** territory changes are traceable.
**Note:** PASSED 2026-11-04 (TC 2060410). Observed (not asserted): each action is written TWICE — two rows with the same `correlationId`, one with `actor.userId` + `eventId`, one with `actor.saUserId`.
#### PARTNER_API_TERRITORIES_016
**Test Description:** An exclusive territory is enforced at deal registration (PRD §5.4: "Exclusive: only this partner may register deals in this region/vertical combination. Conflicts auto-routed to this partner"): a deal registered by ANOTHER partner for a prospect in that country is refused or flagged as a conflict.
**Setup (precondition):** A throwaway partner holds a free rule country exclusively; the fixed Referral partner (`referral_portal`) and the first plan its portal offers.
**Test Steps:**
1. The Referral partner registers a deal with `prospectCountry` = that country.
   → Expected: refused (4xx), or `conflictStatus` ≠ `none`.
**Teardown:** a created deal is rejected (QA approver); the territory and the partner are removed.
**Expected (overall):** exclusive territories protect the holder's market.
**Note:** FAILED 2026-11-04 (TC 2060416, **BUG-API-064**): 201 "Deal registered", `conflictStatus` none — the territory rule is not applied to deals; the deals OpenAPI mentions no territory. Confirm with BE.
#### PARTNER_API_TERRITORIES_017
**Test Description:** Negative of _001 for the effective dates: an `exclusivityEndDate` before the `exclusivityStartDate` is refused with 400 and nothing stored.
**Setup (precondition):** A throwaway partner.
**Test Steps:**
1. POST with start 2026-12-01, end 2026-01-01.
   → Expected: 400.
**Expected (overall):** an inverted date range is rejected.
**Note:** FAILED 2026-11-04 (TC 2060417, **BUG-API-065**): 201 "Territory assigned successfully". UI twin: PARTNER_UI_SA_PARTNER_MODULE_025. Confirm with BE.
### API · CERTIFICATIONS_SA

#### PARTNER_API_CERTIFICATIONS_SA_001
**COVERED (2026-11-17) by PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010 — no separate TC.**
**Note (CROSS-REF):** Grant a certification is already covered by PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010 (certification earned: granted + listed + event + tier re-evaluation), with _020 (grant invalid input) and _022 (re-grant idempotency, fail-by-design). Not re-implemented here to avoid a duplicate test. If a standalone CERTIFICATIONS_SA_001 is required, point it at the same POST /v1/sa/partner-users/{userId}/certifications endpoint.

#### PARTNER_API_CERTIFICATIONS_SA_002
**Test Description:** SA revokes a partner certification: DELETE /sa-partners-api/v1/sa/partner-users/{userId}/certifications/{type} (body reason) soft-revokes it.
**Setup (precondition):** The Sales fixed test member of `run_on` (no invite); any active sales_certified it still holds from an earlier run is revoked first; then the steps below.
**Test Steps:**
1. Revoke the certification (with a reason).
   → Expected: HTTP 200; confirm message; status='revoked'.
2. Verify the cert shows as revoked in the partner's cert list (soft-revoke).
   → Expected: the cert record remains with status='revoked' (not hard-removed).
**Teardown:** nothing to delete — the member keeps its (revoked) cert records; the next run revokes any active one first.
**Expected (overall):** Revoke soft-removes the cert (status='revoked'), kept in the list.
**Note:** PASSED 2026-11-03 (run_20261103_131129) on a fixed test member — the partner and the member are shared, so list checks match this member's own cert (other users hold the same type, and earlier runs leave revoked records). Until then each run invited a throwaway user. Earlier: PASSED. TC↔BE: plan says "certification removed", BE soft-revokes (status='revoked', record kept) — confirm BE. Negative (invalid input/state) counterpart is _012.

#### PARTNER_API_CERTIFICATIONS_SA_003
**Test Description:** SA lists a partner team's certifications: GET /sa-partners-api/v1/sa/partners/{partnerId}/certifications.
**Setup (precondition):** The Sales fixed test member of `run_on` (no invite); any active sales_certified it still holds from an earlier run is revoked first; then the steps below.
**Test Steps:**
1. GET partner certifications (limit=20).
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}.
2. Verify the granted cert appears with schema, scoped to the partner.
   → Expected: cert present with certificationType/status/userId/earnedAt/expiresAt; every row's partnerId == the requested partner.
3. Filter by status=active.
   → Expected: only active certs returned.
**Teardown:** nothing to delete — the member keeps its (revoked) cert records; the next run revokes any active one first.
**Expected (overall):** Partner-scoped cert list, well-formed and filterable.
**Note:** PASSED 2026-11-03 (run_20261103_131129) on a fixed test member — the partner and the member are shared, so list checks match this member's own cert (other users hold the same type, and earlier runs leave revoked records). Until then each run invited a throwaway user. Earlier: PASSED. Filters: status ∈ active/expired/revoked; certificationType enum; expiringWithinDays. Negative (invalid filter/pagination) counterpart is _013.

#### PARTNER_API_CERTIFICATIONS_SA_004
**Test Description:** SA lists certifications expiring soon: GET /sa-partners-api/v1/sa/certifications?expiringWithinDays=N.
**Test Steps:**
1. GET /sa/certifications?expiringWithinDays=30.
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; every returned cert expires within 30 days (an empty result is acceptable — WARN-skip).
2. expiringWithinDays max boundary (365) is accepted.
   → Expected: HTTP 200.
**Expected (overall):** Expiring-cert list returns a well-formed envelope; the expiringWithinDays window is bounded 1..365.
**Note:** PASSED. Confirm BE: the SA-wide list returns total=0 even when active certs exist (visible via the per-partner list _003) — possible scoping/index difference; the filter semantic is asserted on whatever is returned, the empty case is WARN-skipped. Negative (invalid filter/pagination) counterpart is _014.

#### PARTNER_API_CERTIFICATIONS_SA_012
**Test Description:** Negative counterpart of _002 (revoke): five invalid input/state cases, each rejected with its own code + a clear message. All cases run (failures collected).
**Setup (precondition):** The Sales fixed test member of `run_on` (no invite); any active sales_certified it still holds from an earlier run is revoked first; then the steps below.
**Test Steps:** (each case = one DELETE /v1/sa/partner-users/{userId}/certifications/{type})
1. Missing reason → **400** 'reason should not be empty'.
2. Cert not held ('hr_specialist', valid user without it) → expected **404** Not Found ('Active … not found'). **Currently FAILS** — BE returns 400.
3. Ghost userId (well-formed but non-existent) → expected **404** Not Found ('User … not found'). **Currently FAILS** — BE returns 400.
4. Malformed userId ('not-an-id') → **400** 'invalid id'.
5. Already-revoked cert (revoke, then revoke again) → expected **404** Not Found (no active cert). **Currently FAILS** — BE returns 400.
**Teardown:** nothing to delete — the member keeps its (revoked) cert records; the next run revokes any active one first.
**Expected (overall):** Missing reason / malformed id → 400; every not-found target → 404. Never 5xx.
**Note:** PASSED 2026-11-03 (run_20261103_131129) on a fixed test member — the partner and the member are shared, so list checks match this member's own cert (other users hold the same type, and earlier runs leave revoked records). Until then each run invited a throwaway user. Earlier: FAILED (by design / `be_gap`, excluded from merge gate; tracked in Bug_Tracker **BUG-API-019**). Gap (cases 2, 3, 5): a not-found target returns **400** ("not found") instead of **404** — same root cause as the deals get-by-id gap. Cases 1 & 4 are correct. Confirm with BE.

#### PARTNER_API_CERTIFICATIONS_SA_013
**Test Description:** Negative counterpart of _003 (list certs by partner): invalid filter/pagination handled with the correct code — validated cases 4xx, a ghost partner scope 200-empty — never 5xx. All cases run (failures collected).
**Setup (precondition):** SA creates a partner (baseline).
**Test Steps:** (each = one GET /v1/sa/partners/{partnerId}/certifications with the param under test)
1. Bad status enum ('bogus') → **400** 'status must be one of'.
2. Bad certificationType enum ('bogus') → **400** 'certificationType must be one of'.
3. limit over max (999999) → **400** 'must not exceed 100'.
4. Malformed partnerId ('not-an-id') → **400** 'invalid id'.
5. Ghost partnerId (well-formed but non-existent, used as the list SCOPE) → **200** with an empty list (a scope that matches nothing, not a 404).
6. page=0 → **400** 'non-negative' (rejected; never 5xx).
**Expected (overall):** Validated invalid filter/pagination → 4xx; a ghost partner scope → 200-empty; never 5xx.
**Note:** PASSED. Ghost partnerId here is the list SCOPE → 200-empty is accepted (distinct from a ghost PATH id in a get/revoke → 404). page=0 is rejected (400), not lenient.

#### PARTNER_API_CERTIFICATIONS_SA_014
**Test Description:** Negative counterpart of _004 (SA cert list): seven invalid filter/pagination inputs, each rejected with 400 + a clear message (never 5xx). All cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/certifications with an invalid query)
1. Bad status enum ('bogus') → **400** 'status must be one of'.
2. Bad certificationType enum ('bogus') → **400** 'certificationType must be one of'.
3. expiringWithinDays = 0 → **400** 'must not be less than 1'.
4. expiringWithinDays negative → **400** 'must not be less than 1'.
5. expiringWithinDays > 365 (366) → **400** 'must not be greater than 365'.
6. limit over max (999999) → **400** 'limit must not exceed 100'.
7. page=0 → **400** 'non-negative'.
**Expected (overall):** Every invalid filter/pagination rejected with 400; never 5xx. expiringWithinDays bounded 1..365.
**Note:** PASSED.
### API · PARTNER_TEAM

PRD §4.10 "Partner Team Management + Referral Links" — the partner org managing its OWN
members. NOT the SA-side "Partner Directory" (§5.1, where an SA operator browses partner
ORGANISATIONS); that is `PARTNER_UI_SA_PARTNER_MODULE_*`. The backend path segment says
`directory`, the feature is this org's own team list.

Renamed from `TEAM_REFERRAL_LINKS` on 2026-09-16: §4.10 is one feature with two halves, the
team half is deployed and the referral half is not, and the old name covered only the half
that does not exist. Same name as `UI · PARTNER_TEAM` on purpose — one feature, two layers.

#### PARTNER_API_PARTNER_TEAM_001
**Test Description:** Partner admin invites a team member and reads the team directory: POST /sa-partners-api/v1/partner/directory/users, then GET the list and GET the member by id return the same record, scoped to the caller's partnerId.
**Setup (precondition):** The fixed Referral admin's portal session (`referral_portal`). The member is really invited (portal invite, counted on the admin's own quota) and the invitation is cancelled on teardown.
**Test Steps:**
1. Invite a team member with every DTO field (email, firstName, lastName, role='sales').
   → Expected: HTTP 201; body carries userId + email + role.
2. Verify every field sent is echoed unchanged.
   → Expected: email/firstName/lastName/role identical to what was sent; partnerId == the session partner; role within the spec enum (admin|sales|finance|viewer); status is a non-empty string.
3. List the team (limit=50).
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; total is an int ≥ 2 (session user + invited member); the invited member is present with _id/email/role/status/firstName/lastName.
4. Verify partner scoping on the list.
   → Expected: every row's partnerId == the session partner.
5. Verify no credential material in the list.
   → Expected: no password/token/secret/credential/tempPassword key in any row (the INVITE response carries tempPassword by design; the list must not).
6. Read the session user back by id.
   → Expected: HTTP 200 and data.userId == the id requested.
**Teardown:** the invitation is cancelled (SA cancel-invitation); the fixed accounts stay.
**Expected (overall):** a partner admin can invite a member and read it back, scoped to its own partner, with no credential leak.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: FAILED by design at step 6 — **BUG-API-022**. `GET /v1/partner/directory/users/{userId}` ignores the path parameter: asking for the session user returns the invited member instead, and a ghost id (`000000000000000000000000`) or a malformed id (`not-an-id`) both return HTTP 200 with that same record. Partner scoping still holds — a second partner asking for this partner's member gets its OWN user back, never this one — so it is wrong data, not a cross-partner leak (§9.1 intact). Steps 1–5 all pass. Confirm with BE.

#### PARTNER_API_PARTNER_TEAM_002
**Test Description:** Negative counterpart of _001: invalid invite payloads and invalid member ids on /sa-partners-api/v1/partner/directory/users.
**Setup (precondition):** The fixed Referral admin's portal session (`referral_portal`).
**Test Steps:**
1. Invite without `email`.
   → Expected: HTTP 400 (required by DirectoryInvitePartnerUserDto).
2. Invite without `firstName`.
   → Expected: HTTP 400.
3. Invite without `lastName`.
   → Expected: HTTP 400.
4. Invite with role='wizard' (outside the spec enum).
   → Expected: HTTP 400 naming the allowed values.
5. Invite with email='not-an-email'.
   → Expected: HTTP 400 "email must be an email".
6. GET a ghost userId (well-formed ObjectId that does not exist).
   → Expected: HTTP 404 not-found. Self-proving — the endpoint under test is the one that must report it, so no source-service GET is needed.
7. GET a malformed userId ('not-an-id').
   → Expected: HTTP 400 invalid-id.
**Teardown:** nothing to delete (read-only on the fixed admin session).
**Expected (overall):** every invalid input refused with a 4xx that names the problem; never a 5xx.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: FAILED by design at steps 6–7 — **BUG-API-022**, the same root cause as _001 step 6: both ids return HTTP 200 with a real member record. Steps 1–5 all pass, so the BE validates the DTO correctly; only the id lookup is broken. All cases run in one pass (failures collected). Duplicate-email is deliberately NOT here — it is _008 (rule 8). Confirm with BE.

#### PARTNER_API_PARTNER_TEAM_003
**Test Description:** The two per-member rollups: GET /sa-partners-api/v1/partner/directory/users/{userId}/deals and /commissions, both requiring a `partnerId` query. Asserts the envelope, that a registered deal is reachable, that the rollup discriminates between members, and that another partner cannot read these rows by passing this partner's id in the query.
**Setup (precondition):** The fixed Referral admin's portal session (`referral_portal`); the VIEWER fixed test member of the same partner (a viewer cannot register deals, so it has none); one deal registered by the admin; the fixed Channel admin (`channel_portal`) as the second partner.
**Test Steps:**
1. GET the session user's deals.
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; total an int; the deal just registered is present.
2. Verify the deal row is well-formed and partner-scoped.
   → Expected: _id/partnerId/dealType/status/prospectName present; partnerId == the session partner; status within the enum (registered|approved|in_progress|won|lost|expired|rejected); no password/token/secret/credential/tempPassword key.
3. GET the member's commissions.
   → Expected: HTTP 200; data[] a list; total an int. An EMPTY ledger is valid — commission rows are created downstream when a deal is WON.
4. A SECOND partner asks for THIS member's deals.
   → Expected: the other partner sees none of these deals — either 404 (the member is not in the caller's org; what the BE answers since 2026-10-20, and the stronger refusal because it does not even confirm the member exists) or 200 with an empty list. Only a 200 carrying rows is a leak.
5. Compare the session user's rollup against the member's.
   → Expected: different row sets — the member registered nothing.
**Teardown:** nothing to delete; the deal the admin registered stays on the shared Referral partner (deals accumulate — accepted).
**Expected (overall):** per-member rollups return that member's records, scoped by the JWT.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. The `partnerId` query was removed by BE PR #204 (2026-10-29), so the old step 6 is gone and BUG-API-054 is CLOSED (the parameter that was validated then ignored no longer exists). Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: FAILED by design at step 6 — `be_gap` **BUG-API-054** (split out of BUG-API-023, which turned out to be TWO defects) (re-measured 2026-10-20, run_20261020_163754). **Step 5 now PASSES:** the rollup discriminates between members, so the PATH parameter `userId` is honoured — the half of BUG-API-023 recorded on this TC is fixed. **Step 6 still FAILS:** passing another partner's id as the `partnerId` QUERY parameter still returns this partner's own rows — the parameter is validated as a mongodb id and then ignored. Not a leak (the JWT bounds the result) but the parameter is a lie. Triage reports this as SIGNATURE CHANGED. BUG-API-023 was CLOSED 2026-10-20 for the path parameter, and the query parameter was logged as its own bug, **BUG-API-054** (Minor / P3), per one bug per distinct failure. **Step 4** was also corrected: it expected 200 + empty for a cross-partner read, the BE now answers 404, so the step crashed on the better answer and steps 5-6 never ran until 2026-10-20.

#### PARTNER_API_PARTNER_TEAM_004
**Test Description:** Negative counterpart of _003: the required `partnerId` query missing, an invalid status enum, and ghost / malformed ids in both the path and the query.
**Setup (precondition):** The fixed Referral admin's portal session (`referral_portal`). No deal is registered — this TC is about rejection, not data.
**Test Steps:**
1. GET deals with status='bogus'.
   → Expected: HTTP 400 whose body lists every allowed value.
2. GET deals for a ghost userId, then a malformed one.
   → Expected: HTTP 404 and HTTP 400. Self-proving — the endpoint under test is the one that must report it.
**Teardown:** nothing to delete (read-only on the fixed admin session).
**Expected (overall):** every invalid input refused with a 4xx that names the problem; never a 5xx.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. The three `partnerId` cases are gone with the parameter (BE PR #204, 2026-10-29); BUG-API-058 is CLOSED as no longer applicable — before the update a missing, malformed or ghost `partnerId` all answered 200 (run_20261103_110246), i.e. it is ignored. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: FAILED by design at step 5 (`be_gap`, excluded from the merge gate) — **BUG-API-058**. A ghost `partnerId` answers HTTP 200 with 0 rows instead of 404: the value's FORMAT is validated (step 3 refuses `not-an-id` with 400) but its EXISTENCE is not, so a partner that does not exist reads like a real one with no deals. Nothing is disclosed — the 0 rows are not the caller's own. Steps 1–4 pass; step 4 passed from 2026-10-26, which closed BUG-API-032 and, on the positive side in _003, BUG-API-023. Confirm with BE.

#### PARTNER_API_PARTNER_TEAM_005
**Test Description:** A partner admin resets a team member's password and unlocks a locked member: POST /sa-partners-api/v1/partner/directory/users/{userId}/reset-password and /unlock. Both are verified by their EFFECT on login, not by the 2xx alone — the invite's `tempPassword` is the member's real login password, so the suite can prove the old one stopped working and the new one works. No mailbox access is needed.
**Setup (precondition):** The fixed Referral admin's portal session (`referral_portal`) and a fixed test member of the same partner, reset first — never the admin login itself.
**Test Steps:**
1. Log in as the member with its current (temp) password.
   → Expected: HTTP 200. A failure here is a broken precondition, not a defect in the feature.
2. Reset the member's password.
   → Expected: HTTP 200; body carries a `tempPassword` that DIFFERS from the invite one, and `userId` == the member asked for.
3. Log in with the OLD password.
   → Expected: HTTP 401 — the reset actually took effect.
4. Log in with the NEW password.
   → Expected: HTTP 200 — the credential handed back is usable.
5. Send wrong passwords until the account locks.
   → Expected: the account locks; measured 2026-09-17 the 4th consecutive wrong password answers "Too many failed login attempts. Try again in 30 minutes."
6. Log in with the CORRECT password while locked.
   → Expected: refused — the lockout is not cosmetic.
7. Unlock the member.
   → Expected: HTTP 200, `userId` == the member asked for.
8. Log in with the correct password again.
   → Expected: HTTP 200 — the lockout was cleared.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** both actions do what they report: the old credential dies, the new one works, and a locked member can log in again only after unlock.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: FAILED at step 4 since 2026-10-13 — **BUG-API-045** (tracked on PARTNER_API_AUTH_ACCESS_CONTROL_009): after the reset the old password IS refused, but with 400 "Invalid credentials" instead of 401. Steps 5-8 do not run. Previously PASSED. Unlike the read endpoints in _001/_003, this pair HONOURS the `{userId}` path parameter. The lockout threshold is not specified in the PRD (§9.1 does not mention lockout) — 4 attempts / 30 minutes is what staging does today, so a change there will surface as a failure at step 5 rather than silently.

#### PARTNER_API_PARTNER_TEAM_009
**Test Description:** Negative counterpart of _005: a ghost userId, a malformed userId, and what a REPEAT of each action does.
**Setup (precondition):** The fixed Referral admin's portal session (`referral_portal`) and a fixed test member of the same partner, reset first.
**Test Steps:**
1. reset-password and unlock with a ghost userId.
   → Expected: refused with a not-found message on both. Self-proving — the endpoint under test is the one that must report it.
2. reset-password and unlock with a malformed userId.
   → Expected: HTTP 400 "Invalid id" on both.
3. Reset twice in a row, then try the FIRST password.
   → Expected: the two resets return different passwords, and the first no longer authenticates — a re-issued credential supersedes the previous one.
4. Unlock twice on a member that is not locked.
   → Expected: a no-op, never a 5xx and never a refusal — clearing nothing is not an error.
**Teardown:** nothing to delete — the fixed accounts are reused, and the next test's reset puts the member back.
**Expected (overall):** invalid targets are refused, and repeating either action behaves as designed.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED. Rule 8's 409-or-idempotent formula does **not** apply — neither endpoint creates a resource, so a repeat is a mutating action whose correct behaviour was probed rather than assumed (2026-09-17: reset re-issues, unlock no-ops). A ghost userId is refused with **400** rather than 404; that is the service-wide ghost-id convention (the shared `Method.findById` raises `BadRequestException`) and is tracked as a family, not re-filed per endpoint — this TC asserts the refusal and the not-found message, which is the part that protects the caller.

#### PARTNER_API_PARTNER_TEAM_008
**Test Description:** Inviting the same email twice is rejected and creates no second member (rule 8, duplicate/idempotency for a POST that creates a resource).
**Setup (precondition):** The fixed Referral admin's portal session (`referral_portal`). The first invitation is cancelled on teardown.
**Test Steps:**
1. Invite a team member.
   → Expected: HTTP 201 with a userId.
2. Invite the SAME email again.
   → Expected: HTTP 409 Conflict, "A partner user with email ... already exists" (probed 2026-09-16).
3. List the team and count members with that email.
   → Expected: exactly 1 — a 409 that still wrote a row would be the worse bug.
**Teardown:** the invitation is cancelled (SA cancel-invitation); the fixed accounts stay.
**Expected (overall):** the duplicate is refused with 409 and the directory is unchanged.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: PASSED. Its own TC rather than a trailing step of _001: a duplicate failing there would paint the whole create path red and read like "invite is broken".

#### PARTNER_API_PARTNER_TEAM_006
**Note (BLOCKED):** Renamed from `PARTNER_API_TEAM_REFERRAL_LINKS_001`. Referral endpoints absent from the deployed spec (confirmed 2026-06-30: 0 referral paths; still absent in the 101 routes of `v26 @ 0b35609`, 2026-09-16). GET /v1/partner/referral-links not implemented. Unblock when BE ships the referral-links API.

#### PARTNER_API_PARTNER_TEAM_007
**Note (BLOCKED):** Renamed from `PARTNER_API_TEAM_REFERRAL_LINKS_002`. POST /v1/partner/referral-links (create campaign tracking link) not implemented. Note also that §3-E and §8.4 (Referral Attribution) are marked **Rejected / On Hold** in `partner_requirement.xlsx`, so this may not be built at all.

#### PARTNER_API_PARTNER_TEAM_010
**Test Description:** The partner-admin twin of the SA disable/enable route, and the interesting part is where its authority STOPS. Four boundaries, each a different failure if it leaks: disabling yourself is refused, or an admin can lock the org out of itself; a member of another partner answers the same 404 as an id that never existed, or the directory becomes a way to enumerate other orgs' user ids; an org can undo its OWN lock; and an SA-level lock must not be undoable from the partner side, or suspending a user for compliance lasts only until the partner notices.
**Setup (precondition):** Org A: The fixed Referral admin's portal session (`referral_portal`) acting on two fixed test members of its own partner (re-enabled by the next test's reset); org B: the fixed Channel admin (`channel_portal`).
**Test Steps:**
1. Setup: two partner orgs, each with a portal session.
   → Expected: both sessions work and org A has a member to act on.
2. An admin disables a member of its OWN org → 200.
   → Expected: HTTP 200 and the member reads `status: "suspended"`.
3. Disabling YOURSELF is refused.
   → Expected: 400 "You cannot disable your own account".
4. A member of ANOTHER org is refused like a ghost.
   → Expected: a foreign member and a ghost id answer the SAME 4xx (measured: 404), so neither confirms the other org's user exists.
5. The disabled member is enabled again by its own admin.
   → Expected: HTTP 200 — an org must be able to undo its own action.
6. A user SA disabled is NOT re-enabled from the partner side.
   → Expected: **409** "Contact your programme manager".
7. An SA lock takes authority even over an already-locked user.
   → Expected: when the partner disabled the member FIRST and SA then disables the same account, the partner admin still cannot re-enable it — **409**.
**Teardown:** nothing to delete; the members it disabled are re-enabled by the next test's reset.
**Expected (overall):** A partner admin acts within its own org and cannot undo an SA lock, whatever order the locks were applied in.
**Note:** PASSED 2026-11-03 (run_20261103_123019) on fixed accounts. Step 7 now PASSES (partner re-enable after an SA lock on an already partner-disabled user is refused 409) — BUG-API-053 CLOSED, `be_gap` removed. Until then BLOCKED: since 2026-10-29 an invitee signs in only after the e-mailed activation, and staging caps invites at 50 per caller per 24 h. Earlier: Steps 2–6 PASS, including the documented 409 at step 6. Step 7 found the defect: **the 409 holds only when SA disables an ACTIVE user**. If the partner disabled the member first and SA then disables the same account, the SA call answers 200 but the lock stays partner-owned, so the org simply re-enables the user (HTTP 200) and the SA lock is gone. Order of operations decides who owns a lock. Verified both paths side by side on 2026-10-16: clean path → 409, stacked path → 200. Logged as **BUG-API-053** (Major / P1) on 2026-10-20, re-measured unchanged in run_20261020_144710.

### API · RESOURCES_SANDBOX

#### PARTNER_API_RESOURCES_SANDBOX_001
**Note (BLOCKED):** Sandbox endpoints absent from the deployed spec (confirmed 2026-06-30: 0 sandbox paths). No API to request a sandbox reset / apply a profile. Unblock when BE ships the sandbox module.

#### PARTNER_API_RESOURCES_SANDBOX_002
**Note (BLOCKED):** Sandbox endpoints absent (0 sandbox paths, 2026-06-30); also a scheduled CRON (weekly auto-reset, default off). No API to trigger/observe. Unblock when BE ships sandbox + a job trigger.

#### PARTNER_API_RESOURCES_SANDBOX_003
**Note (BLOCKED):** Sandbox endpoints absent (0 sandbox paths, 2026-06-30). No API to run a profile reseed (SMB/Mid-market/Enterprise) or assert the ≤5-min completion.
### API · DASHBOARD_DATA

#### PARTNER_API_DASHBOARD_DATA_001
**Test Description:** Partner dashboard stats: GET /sa-partners-api/v1/partner/portal/dashboard returns the KPI schema (partner JWT).
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET the partner dashboard.
   → Expected: HTTP 200; envelope {statusCode, data{}, message}; `data` is a non-empty object.
2. Verify the KPI schema + no sensitive leak.
   → Expected: `data` has 'partner' (tier/status/openDealsCount), 'deals', 'commissions' sections; no password/token/secret/credential key.
**Teardown:** none — the shared account is only read.
**Expected (overall):** Partner dashboard returns the well-formed KPI schema with no credential leak.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. PARTNER-PORTAL endpoint (needs a partner JWT, not the SA token; SA token → 401). No invalid-input negative (no params); 401 auth belongs to Auth & Access Control. Idempotency: GET read-only → N/A.
#### PARTNER_API_DASHBOARD_DATA_002
**Test Description:** A partner reads its own deal-pipeline KPIs (GET /sa-partners-api/v1/partner/portal/deals/stats). Proves the aggregate is scoped to the caller, is actually computed rather than stubbed, and does not carry the SA-only provisioning block.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET the partner's stats (before).
   -> Expected: HTTP 200; total/openCount/conflictedCount/wonEstimatedAcvCents all present, `int` and >= 0; byStatus carries all 7 statuses and byType all 4 types, zero-filled; sum(byStatus) = total.
2. Check the payload for `byProvisioningState`.
   -> Expected: ABSENT. It is SA-only (AC-19/AC-20, §2.1) and exposes the internal provisioning watchdog, including how many tenants are OVERDUE.
3. Register one deal, then GET the stats again.
   -> Expected: total, byStatus[<the deal's status>] and byType[<the deal's type>] each one more than before; sum(byStatus) = total.
4. Filter by the deal's status, then by a different status.
   -> Expected: each filtered total equals that status's bucket in step 3.
**Teardown:** none — the registered deal stays on the shared partner (no delete endpoint).
**Expected (overall):** the KPI aggregate is caller-scoped, correctly counted, and free of SA-only fields.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Step 2 is the load-bearing assertion. The published Swagger example DOES show `byProvisioningState` on this route because both surfaces share one response DTO, so reading the spec would tell you the opposite of the rule; measured 2026-09-24 the implementation is right and the example is misleading. Step 3 is what proves the aggregate is computed rather than stubbed — reachable here only because the partner owns the data it is counting.

#### PARTNER_API_DASHBOARD_DATA_003
**Test Description:** Negative counterpart of _002: a status outside the enum, and a search term that matches nothing.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET the stats with status='bogus'.
   -> Expected: HTTP 400 listing all seven allowed statuses.
2. GET the stats with a search term that matches no prospect.
   -> Expected: HTTP 200 with total = 0 and the buckets still fully zero-filled — never an error.
**Teardown:** none — the shared account is only read.
**Expected (overall):** an invalid filter is refused and an empty result is distinguished from a failure.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. Step 2 matters more than it looks: a dashboard has to be able to tell "no results" from "request failed", and dropping the buckets on an empty match would make it render blanks instead of zeros.

> **v26 aggregate (added 2026-10-15).** `GET /v1/partner/portal/dashboard` is now ONE call feeding every tile — the browser used to compute them from one page of deals and got them wrong past 100 rows. Measured shape: five sections `partner` / `deals` / `commissions` / `pipeline` / `clients`. The endpoint takes **no parameters**, so _004.._008 have no invalid-input negative (the 401 belongs to Auth & Access Control) and no idempotency case (GET is read-only); _006 and _008 are the guard/negative half of the batch. Per the BE guide §3: `tier` is **withheld on purpose** while the mixed-currency calculation is fixed, commission totals are **0** until accrual is switched on (G5-1), and `clients.byLifecycleState` is always `active`-only — these TCs assert that reality rather than fight it.

#### PARTNER_API_DASHBOARD_DATA_004
**Test Description:** The v26 dashboard is one call that feeds every tile, so its shape is the contract the whole screen is built on. _001 proved three sections exist; this pins all five and their EXACT key sets — an unexpected deal status is a value with no tile to render it, a missing one is a tile that silently shows nothing. Every count must be a non-negative integer, or it renders as "NaN".
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. All five documented sections are present.
   → Expected: `partner`, `deals`, `commissions`, `pipeline`, `clients` all exist on `data`.
2. `deals` carries exactly the documented statuses.
   → Expected: exactly registered / approved / in_progress / won / lost / expired / rejected — no extra key, none missing.
3. `commissions`, `pipeline` and `clients` match too.
   → Expected: `commissions` = the 5 documented *Cents keys; `pipeline` = openCount / openEstimatedAcvCents / closingCount; `clients` = total / activeTotal / byLifecycleState, whose states are exactly active / suspended / churned.
4. Every count is a non-negative integer.
   → Expected: every counter is an `int` (never null, string or bool) and ≥ 0, except `clawbackExposureCents` which is allowed to be negative.
**Teardown:** none — the shared account is only read.
**Expected (overall):** The dashboard returns five sections with exactly the documented keys and well-typed counters.
**Note (FAILED — BUG-API-068):** 2026-11-16 (run_20261116_131552, re-run run_20261116_134616): steps 3–4 fail — the `commissions` section carries an extra `"_id": null` (the MongoDB group key), on both the Channel and the Referral partner; the other sections are clean. Earlier: PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED (2026-10-15).

#### PARTNER_API_DASHBOARD_DATA_005
**Test Description:** The whole reason this endpoint exists is that the browser computed these tiles from one page of deals and got them wrong. So the numbers must be internally consistent: `pipeline.openCount` equals `partner.openDealsCount` (two tiles, one truth), `openCount` equals the three open statuses added up, and `closingCount` is a SUBSET of `deals.in_progress` — the BE guide is explicit that it must never be added to the deal counts. Registering one real deal then proves the aggregate is computed live rather than served stale.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. The partner reads its pipeline.
   → Expected: `pipeline.openCount` is an int ≥ 0.
2. `openCount` and `partner.openDealsCount` are one truth.
   → Expected: the two fields are equal in the same response.
3. Registering one deal moves the aggregate by exactly one.
   → Expected: `deals.registered` and `pipeline.openCount` each increase by exactly 1.
4. openCount is the open statuses, closingCount a subset.
   → Expected: `openCount == registered + approved + in_progress`; `closingCount <= deals.in_progress`; the two open-count fields still agree after the write.
**Teardown:** none — the registered deal stays on the shared partner (no delete endpoint).
**Expected (overall):** The dashboard pipeline agrees with itself and moves with real deals.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED (2026-10-15).

#### PARTNER_API_DASHBOARD_DATA_006
**Test Description:** Contract of the dashboard `tier` block — what the portal's Tier & Performance panel renders (T12M ARR, "<amount> more to <next tier>", the progress bar). The block must be complete and typed, its tier names must sit on the programme ladder with `nextTier` one rung above `current`, it must agree with the partner's own tier label, and a FRESH partner must show the exact starting values.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. The dashboard carries a tier block with every field typed.
   → Expected: `data.tier` is an object with `current`, `projectedTier`, `nextTier`, `arrCents`, `remainingToNextCents`, `progressPct`, `currency`; the cents fields are integers ≥ 0, `progressPct` is a number in 0..100, `currency` is a 3-letter ISO code.
2. Tier names are on the ladder; `nextTier` is one rung above `current`.
   → Expected: `current` and `projectedTier` are one of registered / select / advanced / premier; `nextTier` is the tier right after `current` (none at premier).
3. The tier block agrees with the partner's tier label.
   → Expected: `partner.tier` is present and equals `tier.current`.
4. The position on the ladder is consistent.
   → Expected: at the top (`nextTier` none) `remainingToNextCents` = 0 and `progressPct` = 100; below it `remainingToNextCents` > 0 and `progressPct` < 100.
**Teardown:** none — read only.
**Expected (overall):** The dashboard tier block is complete, on the ladder and consistent with the partner.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED 2026-10-22 (fresh partner: registered → select, arrCents 0, remainingToNextCents 5,000,000, progressPct 0, USD). Negative: GET with no parameters — no invalid-input surface. Idempotency: read-only, N/A. **History:** until 2026-10-22 this TC was a GUARD asserting the block was ABSENT (the BE withheld tier while the mixed-currency calculation was being fixed). On 2026-10-22 the BE shipped `data.tier` with an explicit `currency` and the FE rebuilt the Tier & Performance panel on it (BUG-UI-014 / BUG-UI-007 closed), so the guard was rewritten into this contract test (team decision 2026-10-22).

#### PARTNER_API_DASHBOARD_DATA_007
**Test Description:** Five money tiles the UI must not combine. `earnedYtdCents` and `totalPaidCents` are BOTH year-to-date but counted on different clocks — one by accrual date, one by payment date — so a commission accrued in December and paid in January lands in a different year in each. Subtracting them is meaningless. What IS always true is that year-to-date earnings cannot exceed lifetime earnings, and that invariant holds at every value including the zeros staging returns today.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. All five commission totals are present as integers.
   → Expected: the 5 documented keys exist and every value is an `int` in minor units.
2. Year-to-date earnings never exceed lifetime.
   → Expected: `earnedYtdCents <= totalEarnedCents`.
3. Amounts are minor units with no currency to assume.
   → Expected: every key ends in `Cents`; pending and paid are not negative. The absence of a currency code is recorded as the documented gap (§3) so the FE never hard-codes `$`.
**Teardown:** none — the shared account is only read.
**Expected (overall):** The dashboard commission totals obey their documented arithmetic.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED (2026-10-15) against the all-zero baseline. The invariants are value-independent, so this stays meaningful once commission accrual is switched on.

#### PARTNER_API_DASHBOARD_DATA_008
**Test Description:** The dashboard embeds the whole partner document, so internal workflow state travels to a partner-facing screen. `approvalChain`, `approvalRequesterId`, `requiredApprovers` and `approvedBy` tell a partner who inside BlazeUp reviews it and how many approvals its application needed; `__v` and `schemaVersion` are raw storage bookkeeping. _001 already covers credential-shaped leaks (password/token/secret); this is about internal SA workflow fields, which are not secrets but are nobody's business but SA's.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. Read the dashboard partner object.
   → Expected: a non-empty `partner` object is returned.
2. No SA-only workflow field reaches the partner.
   → Expected: none of internalNotes / assignedSaUserId / approvalChain / approvalRequesterId / requiredApprovers / approvers / approvedBy appears.
3. No raw database bookkeeping either.
   → Expected: neither `__v` nor `schemaVersion` appears — a partner surface should carry a mapped view, not the raw document.
**Teardown:** none — the shared account is only read.
**Expected (overall):** The dashboard partner object carries only partner-facing fields.
**Note (FAILS by design — `be_gap`, BUG-API-046):** 2026-11-26 (run_20261126_124652): step 3 PASSES — BUG-API-047 CLOSED 2026-11-27, marker narrowed to BUG-API-046; step 2 still FAILS. Earlier (2026-10-16): FAIL (BUG-API-046, BUG-API-047 — unchanged) 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: Step 2 found `approvalChain`, `approvalRequesterId`, `requiredApprovers`, `approvedBy` (**BUG-API-046** — a partner can read who reviews its account and how many approvals it needed); step 3 found `__v`, `schemaVersion` (**BUG-API-047** — contract hygiene, Minor). Both come from one root cause: the dashboard serialises the raw partner document instead of a mapped view, so the BE guide §5 item "profile and dashboard `partner` object trimmed to an allow-list" will most likely close both. They are tracked separately anyway, because a partial allow-list could cover the approval fields and still leave the storage fields behind.

> **SA partner analytics (added 2026-10-20, PR #148).** `GET /v1/sa/partner-analytics` is the SA twin of the partner dashboard: one aggregated read, because the SA Analytics page used to compute its figures in the browser from the first 100 partners and deals. Filed under DASHBOARD_DATA rather than a new feature code (QA decision 2026-10-20), which keeps codes 17+ for the five plan features that have no code yet. Money is reported per currency with no conversion; `scopes` says which figures follow the date range. Every documented property held — no defect found.

#### PARTNER_API_DASHBOARD_DATA_009
**Test Description:** The SA Analytics page is built on this one call, so its shape is the contract. Beyond presence, the partner breakdowns must each add back up to the total — three tiles that each sum to a different number would be three different truths about the same programme — and the leaderboard must expose only the documented non-sensitive fields about OTHER partners.
**Setup (precondition):** None — read-only, SA token.
**Test Steps:**
1. All eight documented sections are present.
   → Expected: `generatedAt`, `reportingCurrency`, `range`, `scopes`, `partners`, `topPartners`, `deals`, `commissions`.
2. No params means all time, reported in USD.
   → Expected: `range` = `{from: null, to: null, allTime: true}`, `reportingCurrency` = USD, `generatedAt` within 5 minutes of now.
3. `scopes` maps every figure exactly as documented.
   → Expected: partners / topPartners / commissionsClawbackExposure = `snapshot`; deals / commissionsPending = `range`.
4. Every partner breakdown adds back up to the total.
   → Expected: `byStatus`, `byTier` and `byType` each sum to `partners.total`, and `activeCount` equals `byStatus.active`.
5. The leaderboard is sorted and exposes no sensitive field.
   → Expected: at most `limit` rows, sorted by `tierArrCents` descending, each row carrying only id / name / code / tier / type / status / tierArrCents.
**Teardown:** none (read-only).
**Expected (overall):** The SA analytics envelope is complete and its partner counts agree.
**Note:** PASSED (2026-10-20). Measured: 5,096 partners, and all three breakdowns sum to exactly that.

#### PARTNER_API_DASHBOARD_DATA_010
**Test Description:** The reason PR #148 exists: a VND 2.4bn deal used to be read as $2.4bn. Analytics therefore reports won ACV as ONE ROW PER CURRENCY with no conversion. This holds the rows to their own arithmetic — one row per currency, each average equal to its total over its count, the documented ordering — and reconciles the counts with the funnel, so a row cannot be double-counted or lost. Won deals with no stored currency (everything before PR #148) form a `currency: null` row, which is a legitimate value and must sort like any other.
**Setup (precondition):** None — read-only, SA token.
**Test Steps:**
1. Read the per-currency won-ACV rows.
   → Expected: `deals.wonAcvByCurrency` is a list of rows.
2. One row per currency, each internally consistent.
   → Expected: no currency appears twice, and every row's `averageCents` equals `totalCents / wonCount` (±1 for rounding).
3. Rows are ordered by wonCount, ties by currency code.
   → Expected: `wonCount` descending; the `null` row takes its place by count, not last.
4. The rows reconcile with the funnel — nothing lost or doubled.
   → Expected: Σ `wonCount` = `funnel.won` + `funnel.excludedDirectAttach`, and `commissions.byCurrency` carries no null-currency row.
**Teardown:** none (read-only).
**Expected (overall):** Won ACV is reported per currency and reconciles with the funnel.
**Note:** PASSED (2026-10-20). Measured: 278 won deals with no currency + 5 in USD = 283 = 261 won + 22 direct-attach. The null row sorts FIRST today because it has the most deals.

#### PARTNER_API_DASHBOARD_DATA_011
**Test Description:** Each funnel step is a subset of the one before, so registered ≥ approved ≥ closed ≥ won. The three rates must be exactly what those counts imply — recomputed here, not trusted — as fractions 0–1 rounded to 4 decimals. And a rate with nothing to divide by must be `null`, not 0: "0% win rate" and "no deals closed yet" are different statements, and the page is told to show the second as "n/a".
**Setup (precondition):** None — read-only, SA token.
**Test Steps:**
1. The funnel steps are cumulative.
   → Expected: registered ≥ approved ≥ closed ≥ won.
2. Each rate is exactly what its counts imply.
   → Expected: approvalRate = approved/registered, winRate = won/closed, overallRate = won/registered, each rounded to 4 decimals and between 0 and 1.
3. A window with no deals reports null rates, not 0%.
   → Expected: with `to=2000-01-02` every rate is `null`.
**Teardown:** none (read-only).
**Expected (overall):** The funnel is cumulative and its rates are exact, null when undefined.
**Note:** PASSED (2026-10-20). Measured 2174 ≥ 593 ≥ 315 ≥ 261; the three rates matched the recomputed fractions exactly.

#### PARTNER_API_DASHBOARD_DATA_012
**Test Description:** "July to September" is `from=2026-07-01&to=2026-10-01`, so a boundary in the wrong direction double-counts or drops a whole day at every month edge. The boundary is proven on a deal this test registers, at its exact `createdAt`, with windows one millisecond wide — narrow enough that no other deal on staging can land in them. The scopes are held too: deals follow the range, partner counts must not.
**Setup (precondition):** An active seeded partner + a published plan; one deal is registered and its `createdAt` read.
**Test Steps:**
1. Setup: register one deal and read its exact createdAt.
   → Expected: the deal carries a millisecond `createdAt`.
2. `from` is INCLUSIVE — a window starting at createdAt counts it.
   → Expected: `from=createdAt, to=createdAt+1ms` → `deals.total` ≥ 1.
3. `to` is EXCLUSIVE — a window ending at createdAt does not.
   → Expected: `from=createdAt−1ms, to=createdAt` → `deals.total` = 0.
4. An offset is converted to UTC, and echoed in UTC.
   → Expected: `from=2026-10-01T00:00:00+07:00` reads back as `2026-09-30T17:00:00.000Z`.
5. Deals follow the range; partner counts do not.
   → Expected: `partners.total` is identical in the 1 ms window and all-time; `deals.total` is smaller.
**Teardown:** The seeded partner is deleted by its fixture.
**Expected (overall):** `from` is inclusive, `to` is exclusive, and each figure keeps its scope.
**Note:** PASSED (2026-10-20).

#### PARTNER_API_DASHBOARD_DATA_013
**Test Description:** Negative counterpart of _009.._012. A refused query is the only safe answer to a bad filter: a date the BE silently reinterprets (a date-time with no offset read as local time, or a reversed range read as empty) would render plausible but wrong figures. Both edges of `topLimit` are also proven ACCEPTED, so the refusals are a range check rather than a broken parameter. All cases run and failures are collected.
**Setup (precondition):** None — read-only, SA token.
**Test Steps:**
1. `topLimit` outside 1..50 is refused; both edges accepted.
   → Expected: 0, 51 and "abc" answer 400; 1 and 50 answer 200 with at most that many rows.
2. A malformed or offset-less date is refused.
   → Expected: `2026-13-01`, `01/07/2026` and `2026-07-01T00:00:00` (no offset) each answer 400.
3. An impossible range is refused, not read as empty.
   → Expected: a reversed range, `from == to`, a date before 2000-01-01 and one after 2100-01-01 each answer 400.
**Teardown:** none (read-only).
**Expected (overall):** Every invalid analytics query is refused with 400.
**Note:** PASSED (2026-10-20). Each refusal carries the documented message, e.g. "Invalid date range: from must be earlier than to".

#### PARTNER_API_DASHBOARD_DATA_014
**Test Description:** Negative. The analytics read spans EVERY partner — the leaderboard alone names other partners and their ARR — so it must be closed to anything but an SA token. A partner who could read it would see its competitors' standing in the programme.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. Setup: a partner-portal session.
   → Expected: the session is established.
2. A PARTNER token is refused.
   → Expected: 401 or 403.
3. No token at all is refused.
   → Expected: 401.
**Teardown:** none — the shared account is only read.
**Expected (overall):** SA analytics answers to an SA token only.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED (2026-10-20). Both answer 401.

### API · CRM_INTEGRATION

> All BLOCKED — downstream CRM connector (events are consumed by the connectors/CRM service, not reachable from this domain). The API-observable events are covered by DEAL_010 / AUDIT_LOG_*; the CRM-side effects are out of scope here. Unblock when CRM verification is exposed to QA.

#### PARTNER_API_CRM_INTEGRATION_001
**Note (BLOCKED):** "Deal registered → dogfood CRM opportunity created." CRM side not reachable.

#### PARTNER_API_CRM_INTEGRATION_002
**Note (BLOCKED):** "Deal protection extended → CRM opportunity meta updated." CRM side not reachable.

#### PARTNER_API_CRM_INTEGRATION_003
**Note (BLOCKED):** "Deal lost → CRM Close Lost + close reason." CRM side not reachable.

#### PARTNER_API_CRM_INTEGRATION_004
**Note (BLOCKED):** "Deal expired → CRM mark stale + SA task." Depends on the expiry CRON + the CRM connector, neither reachable.

#### PARTNER_API_CRM_INTEGRATION_005
**Note (BLOCKED):** "client.health_alert → CRM task." Depends on the MSP/client-health module (also absent) + the CRM connector.

### API · EVENT_ARCHITECTURE

#### PARTNER_API_EVENT_ARCHITECTURE_001
**Note (BLOCKED):** Kafka envelope/metadata is an internal event-bus property with no API to inspect it directly. Event presence is partially observable via the SA audit log (DEAL_010 / AUDIT_LOG_*), but the literal "Kafka standard envelope" assertion isn't API-verifiable. Re-scope to the audit-log envelope, or verify via BE/infra.
### API · PARTNER_PORTAL

> All partner-portal endpoints need a PARTNER JWT (not the SA token). The session is
> minted self-contained from the SA side via `utils.partner_portal.mint_partner_session`
> (create + approve partner, invite user, partner login). All read endpoints are GET
> (read-only → idempotency N/A). No sa-plans dependency except _002 (deal detail).

#### PARTNER_API_PARTNER_PORTAL_001
**Test Description:** Partner retrieves its own account profile: GET /partner/portal/profile.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET own profile.
   → Expected: HTTP 200; `data` is the logged-in partner's account (id==own, code/email/tier/status present); no password/token/secret/credential key.
**Teardown:** none — the shared account is only read.
**Expected (overall):** Own profile returned, no credential leak.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. No params (no input-negative; 401 → Auth feature). GET → idempotency N/A.

#### PARTNER_API_PARTNER_PORTAL_002
**Test Description:** Partner retrieves its own deal by id: GET /partner/portal/deals/{id} — full record.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET the own deal by id.
   → Expected: HTTP 200; the returned id matches; partnerId == the logged-in partner; dealType/prospectName/status present.
**Teardown:** none — the registered deal stays on the shared partner.
**Expected (overall):** A partner can read the full record of its own deal.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Negative (invalid id) counterpart is _012.

#### PARTNER_API_PARTNER_PORTAL_003
**Test Description:** Partner retrieves its own certifications: GET /partner/portal/certifications.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET own certifications.
   → Expected: HTTP 200; `data` is a non-empty list.
2. Verify the granted cert appears with the right schema.
   → Expected: the granted cert is present with status + earnedAt + expiresAt.
**Teardown:** the granted certification is revoked.
**Expected (overall):** Own certs listed with the right schema.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Negative (invalid filter) counterpart is _013.

#### PARTNER_API_PARTNER_PORTAL_004
**Test Description:** Partner retrieves its own commission summary: GET /partner/portal/commissions/summary.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET own commission summary.
   → Expected: HTTP 200; totalEarnedCents/totalPendingCents/totalPaidCents are non-negative ints (+ clawbackExposureCents).
**Teardown:** none — the shared account is only read.
**Expected (overall):** Earned/pending/paid totals returned.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. No params (no input-negative); GET → idempotency N/A.

#### PARTNER_API_PARTNER_PORTAL_005
**Test Description:** Partner retrieves its own assigned territories: GET /partner/portal/territories.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET own territories.
   → Expected: HTTP 200; `data` is a non-empty list; the assigned territory appears and every row is scoped to the partner (partnerId == own).
**Teardown:** the assigned territory is deleted.
**Expected (overall):** Own territories returned, scoped.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. No params (no input-negative); GET → idempotency N/A.

#### PARTNER_API_PARTNER_PORTAL_006
**Test Description:** Partner retrieves its own tier commission rates: GET /partner/portal/rates.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET own commission rates.
   → Expected: HTTP 200; `data` is a well-formed list of tier rates (may be empty for the registered tier — WARN-skip).
**Teardown:** none — the shared account is only read.
**Expected (overall):** Tier-specific rates returned as a list.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. Rates list is empty for a registered-tier partner on staging (still a well-formed list). No params (no input-negative); GET → idempotency N/A.
#### PARTNER_API_PARTNER_PORTAL_007
**Test Description:** A partner reads the module catalogue (GET /sa-partners-api/v1/partner/portal/modules) and its team's certifications (GET .../portal/team/certifications). The certification leg is proven by effect: the list is empty, SA grants one, and the same call then returns it.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E). Writes are accepted on it (2026-11-02): deals accumulate (no delete), everything else the TC adds is removed. BLOCKED when the account is not configured.
**Test Steps:**
1. GET the module catalogue.
   → Expected: HTTP 200; envelope {statusCode, data[], total, message}; total > 0; every row carries a non-empty `_id` and `name`.
2. Filter modules by `name` using a name taken from step 1.
   → Expected: only rows with that name, and at least one row.
3. GET the team certifications before the grant.
   → Expected: a total ≥ 0 (recorded).
4. SA grants `sales_certified` to the session user, then GET the team certifications again.
   → Expected: total = before or before + 1 (a re-grant renews); the user's row carries _id/partnerId/userId/certificationType/status/earnedAt; certificationType matches; status within (active|expired|revoked); partnerId is the caller's; no password/token/secret/credential key.
5. Filter by `status`, then by `certificationType`.
   → Expected: each returns only matching rows, and not an empty page.
**Teardown:** the granted certification is revoked.
**Expected (overall):** both catalogue reads are partner-scoped, well-formed, and reflect state rather than merely answering 200.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow); counts are now compared before / after instead of against a fresh partner's zeros. Earlier: PASSED. Step 3 exists so step 4 means something — asserting "a certification is listed" against a partner that already had one would pass without the grant working.

#### PARTNER_API_PARTNER_PORTAL_008
**Test Description:** Negative counterpart of _007: enum values outside the spec, a filter that matches nothing, bad pagination, and the `groupByCategory` view.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. Team certifications with status='bogus', then certificationType='bogus'.
   → Expected: HTTP 400 on both; the status body lists active|expired|revoked.
2. Modules filtered by a name that matches nothing.
   → Expected: HTTP 200 with an empty page — no match is not an error.
3. Modules with limit=-1, limit=0, page='abc'.
   → Expected: HTTP 400 on all three.
4. Modules with groupByCategory=true.
   → Expected: rows that can be used — a category name and its members.
**Teardown:** none — the shared account is only read.
**Expected (overall):** invalid input is refused, an empty result is distinguished from an error, and the grouped view is usable.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: FAILED by design at steps 3–4 — **BUG-API-026**. (a) `groupByCategory=true` answers 200 with 10 rows that are each exactly `{"_id": "undefined"}` — the literal JavaScript string where an id belongs, no category name, no members; the view is unusable. (b) No pagination value is validated: `limit=-1`, `limit=0` and `page='abc'` all answer 200 with the whole catalogue. The pagination half is the same class as BUG-API-025 on `/v1/sa/deals`, but stricter here — `/sa/deals` at least refuses `limit=-1`, this endpoint refuses nothing. Steps 1–2 pass.

#### PARTNER_API_PARTNER_PORTAL_012
**Test Description:** Negative counterpart of _002 (own deal by id): a ghost / malformed deal id is rejected with the correct code. All cases run (failures collected).
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:** (each case = one GET /partner/portal/deals/{id})
1. Ghost id (well-formed but non-existent, 000000000000000000000000) → **404** Not Found, message "not found".
2. Malformed id ('not-an-id') → **400** Bad Request, message "invalid id".
**Teardown:** none — the shared account is only read.
**Expected (overall):** Non-existent id → 404; malformed id → 400; never 5xx.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. Notable: this partner-portal endpoint correctly returns **404** for a ghost id — unlike the SA-side get-by-id endpoints which return 400 (the systemic gap tracked in Bug_Tracker BUG-API-006…019). The test pins the correct 404 so a regression would be caught.

#### PARTNER_API_PARTNER_PORTAL_013
**Test Description:** Negative counterpart of _003 (own certs): three invalid filters, each rejected with 400 + a clear message (never 5xx). All cases run (failures collected).
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:** (each case = one GET /partner/portal/certifications with an invalid filter)
1. Bad status enum ('bogus') → **400** 'status must be one of'.
2. Bad certificationType enum ('bogus') → **400** 'certificationType must be one of'.
3. limit over max (999999) → **400** 'must not exceed'.
**Teardown:** none — the shared account is only read.
**Expected (overall):** Invalid cert filter rejected with 400; never 5xx.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED.

#### PARTNER_API_PARTNER_PORTAL_009
**Test Description:** A partner reads the three catalogues the deal-registration wizard uses: GET /sa-partners-api/v1/partner/portal/plans, GET .../plans/{id} and GET .../countries. Proves the envelope, that every row is a PUBLISHED standard edition, that plan keys are unique, and that the detail route returns the same plan the list advertised.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET the catalogue.
   -> Expected: HTTP 200, `data` a non-empty list.
2. Check every row.
   -> Expected: carries _id/planId/displayName/edition/billingCycle/currency/basePrice/status; `status` = `published`; `edition` within (starter|pro|enterprise) - custom/bespoke are excluded by the service, so a row outside that set means the filter regressed; no password/token/secret/credential key.
3. Check the keys across the catalogue.
   -> Expected: `_id` unique and `planId` unique - the picker must not be able to show a duplicate.
4. GET .../plans/{planId} for the first row, keyed by its `planId` slug (the route is `plans/:planId`).
   -> Expected: the same `_id`, and `planId`/`displayName`/`edition`/`billingCycle`/`currency` identical to the list row; `status` still `published`.
5. GET the country lookup.
   -> Expected: at least 200 entries (~250 ISO 3166-1 countries; a shorter list means the lookup is truncated and partners cannot register a deal for the missing markets); every row carries a non-blank _id/name/alpha2Code/alpha3Code; alpha2Code is 2 chars and alpha3Code 3; `_id` EQUALS alpha2Code, because the picker submits `_id`; no duplicate alpha2Code.
6. Search countries for 'viet', 'VIET' and 'Viet'.
   -> Expected: each returns at least one row, every returned name contains the term case-insensitively, and the result is shorter than the full list.
**Teardown:** none — the shared account is only read.
**Expected (overall):** the catalogue exposes published standard plans only and the detail route is exact.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED. Measured 2026-09-23: 3 plans, editions {starter, pro, enterprise}, all `published`. Step 2 is the load-bearing one - this list feeds the deal wizard, so an unpublished or bespoke plan leaking into it would be offered to partners. Updated 2026-10-14: step 4 used to look the plan up by `_id`, the only key the BE accepted then (BUG-API-029). The BE now resolves the documented `planId` slug and answers 404 for `_id`, so step 4 failed until it was switched to the slug - a test change, not a product defect.

#### PARTNER_API_PARTNER_PORTAL_010
**Test Description:** Negative counterpart of _009: the documented plan key, a key that matches nothing, and keys that are not ids at all.
**Setup (precondition):** The fixed Referral partner's portal session (`PARTNER_REFERRAL_*`, signed in once per run with 2FA; shared with the referral E2E, so only READ here). BLOCKED when the account is not configured.
**Test Steps:**
1. GET .../plans/{planId slug} using the `planId` of a plan the catalogue just returned.
   -> Expected: HTTP 200 - the route is declared `plans/:planId` and its @ApiParam documents a kebab-case slug.
2. GET .../plans/{ghost id}.
   -> Expected: HTTP 404 naming the key that was not found.
3. GET .../plans/{'not-a-plan', '%20', 'null'}.
   -> Expected: a 4xx on each (400 or 404), never 200 and never 5xx.
**Teardown:** none — the shared account is only read.
**Expected (overall):** the documented key resolves and every invalid key is refused.
**Note:** PASS 2026-11-02 on the fixed Referral partner — until then each run minted a throwaway partner + user, which no longer signs in without the emailed activation link (KYB/KYC flow). Earlier: PASSED (2026-10-14) - BUG-API-029 is fixed and closed. Step 1 now resolves: `full-modules-ss` -> 200. Step 2: ghost key -> 404 naming it. Step 3: `not-a-plan` -> 404, `%20` -> 400, `null` -> 404 - every one a 4xx, none a 200 or 5xx, which is what the step asserts. History: the BE used to query `{ _id: planId }`, so the documented slug answered 400 "Invalid id" while `_id` answered 200; it now resolves the slug, and `_id` answers 404. Anything that still calls the detail route with `_id` (the deal wizard did, per the original note) breaks with this fix - checked separately on the UI side.

#### PARTNER_API_PARTNER_PORTAL_014
**Test Description:** Requirement 13.1: the portal plan list (`GET /partner/portal/plans`) is exactly the catalog's published standard plans, and a deal registered on a draft or an archived plan is refused.
**Setup (precondition):** The fixed Referral partner (`referral_portal`); from the SA catalog the published standard plans and a draft and an archived starter plan.
**Test Steps:**
1. Compare the portal list with the SA catalog.
   → Expected: the same plan `_id`s.
2. Register a deal on a draft starter plan.
   → Expected: 4xx (404 "We couldn't find an available billing plan …").
3. Register a deal on an archived starter plan.
   → Expected: 4xx, same message.
**Teardown:** a deal created by mistake is rejected (QA approver).
**Expected (overall):** only published standard plans can be selected.
**Note:** PASSED 2026-11-04 (TC 2060914, run_20261104_154321). Negative steps 2–3 included; idempotency N/A (no create succeeds). Complements PARTNER_API_PARTNER_PORTAL_009 (every listed plan is published + standard).
### API · SECURITY_COMPLIANCE

#### PARTNER_API_SECURITY_COMPLIANCE_001
**Test Description:** Every SA action writes a well-formed, correlated audit entry: performing a reason-carrying SA action produces a GET /v1/sa/audit-logs entry that carries actor + action + reasoning + correlationId (+ a resource reference), leaking no sensitive field.
**Setup (precondition):** SA creates a partner (the action target); build a unique tier-change reason.
**Test Steps:**
1. Perform a reason-carrying SA action: change the partner's tier to 'select' with a reason.
   → Expected: HTTP 200; tier == 'select'.
2. Verify the action wrote an audit entry (GET /v1/sa/audit-logs, retry up to 3× for eventual consistency).
   → Expected: an entry whose action mentions "tier" references this partner.
3. Verify the entry carries the governance fields.
   → Expected: actor (with a type, e.g. 'sa-staff'); action (non-empty string); correlationId (a UUID); reasoning captured (after.reason == the supplied reason); resource.id references the acted-on partner; no password/token/secret key.
**Teardown:** delete the parent partner.
**Expected (overall):** An SA action is fully audited — actor, action, reasoning, and a correlation ID — with a resource reference and no sensitive leak.
**Note:** PASSED. Reasoning is captured under `after.reason` for reason-carrying actions (tier change / deactivate / resolve). No invalid-input negative (side-effect verification; audit-log query negatives are AUDIT_LOG_005). Idempotency N/A (side-effect, not a create). Complements DEAL_010 (event published) / ACCOUNT_MANAGEMENT_004 (decline reason audit-logged).

#### PARTNER_API_SECURITY_COMPLIANCE_002
**Test Description:** Prospect data minimization: registering a deal with extra, unnecessary PII (SSN, date of birth, national id, passport — fields the CreateDealDto does not define) must NOT persist them.
**Setup (precondition):** SA creates a partner; pick a plan; build a deal payload that injects unnecessary PII fields (prospectSsn, prospectDateOfBirth, prospectNationalId, prospectPassportNumber).
**Test Steps:**
1. Register the deal (with the unnecessary PII fields).
   → Expected: accepted (HTTP 201, envelope statusCode 200) + server-assigned id — the BE accepts + strips (does not reject).
2. Verify the create response persists NONE of the unnecessary PII fields.
   → Expected: prospectSsn / prospectDateOfBirth / prospectNationalId / prospectPassportNumber absent from the stored deal.
3. Verify a follow-up GET confirms the PII is not stored.
   → Expected: GET /v1/sa/deals/{id} returns none of those fields.
**Teardown:** delete the parent partner.
**Expected (overall):** Unnecessary PII is not persisted (data minimization) — the "not persisted" branch of "rejected or not persisted".
**Note:** PASSED. BE STRIPS unknown fields silently (accepts 201, drops them) rather than rejecting with 400 — both satisfy the requirement; if a stricter policy wants a 400 on unknown fields, confirm with BE. This security check IS the unwanted-input scenario (no separate negative); happy-path register is _001 of DEAL_REGISTRATION_PIPELINE. Idempotency N/A.

#### PARTNER_API_SECURITY_COMPLIANCE_003
**Note (BLOCKED):** Data residency (UAE regional storage) is an infra/region property with no API to confirm where data is stored. Verify via infra/DB review, not API.
### API · AUDIT_LOG

#### PARTNER_API_AUDIT_LOG_001
**Test Description:** SA lists audit log entries: GET /sa-partners-api/v1/sa/audit-logs returns a paginated, filterable, well-formed audit trail.
**Test Steps:**
1. GET audit-logs (page=1, limit=5).
   → Expected: HTTP 200, envelope {statusCode, data[], total, message}.
2. Check pagination.
   → Expected: returned page size ≤ limit.
3. Check each entry's schema + no sensitive leak.
   → Expected: id/action/category/severity/createdAt present with right types; actor/resource are objects; no password/token/secret keys.
4. Filter by category (taken from the first entry).
   → Expected: only entries of that category are returned.
**Expected (overall):** Audit-log list returns a correct, paginated, filterable envelope with well-formed, non-sensitive entries.
**Note:** PASSED — verified 2026-06-25. Read-only (no setup/cleanup, no sa-plans dependency).

#### PARTNER_API_AUDIT_LOG_002
**Test Description:** SA retrieves audit-log KPI stats: GET /sa-partners-api/v1/sa/audit-logs/stats returns 24h counters + chain integrity.
**Test Steps:**
1. GET audit-logs/stats.
   → Expected: HTTP 200, envelope {statusCode, data{}, message}.
2. Check KPI fields + types.
   → Expected: totalEvents24h/criticalEvents24h/warnings24h/uniqueActors24h are non-negative ints; chainIntegrityPct is a 0..100 percentage.
3. Check internal consistency.
   → Expected: critical/warnings/uniqueActors counts never exceed totalEvents24h.
**Expected (overall):** Stats endpoint returns well-typed, internally-consistent 24h KPIs.
**Note:** PASSED — verified 2026-06-25. Read-only, no params (so no invalid-input negative), no sa-plans dependency.

#### PARTNER_API_AUDIT_LOG_003
**Test Description:** SA exports the audit log as JSON or CSV: GET /sa-partners-api/v1/sa/audit-logs/export returns a downloadable file (capped at 10000 rows).
**Test Steps:**
1. Export format=json.
   → Expected: 200, content-type application/json, body is a JSON array; ≤10000 rows; each row has _id/action/category/severity/createdAt.
2. Export format=csv.
   → Expected: 200, content-type text/csv, header row carries audit columns.
3. No format param.
   → Expected: 200, defaults to CSV.
**Expected (overall):** Audit-log export returns a well-formed JSON or CSV file (default CSV), within the 10000-row cap.
**Note:** PASSED — verified 2026-06-25. format enum [csv, json], default csv. No sa-plans dependency.

#### PARTNER_API_AUDIT_LOG_004
**Test Description:** SA retrieves a single audit-log entry by id: GET /sa-partners-api/v1/sa/audit-logs/{id} returns the full entry.
**Test Steps:**
1. List with limit=1 to pick a real entry id.
   → Expected: an entry with an _id (skip if the log is empty).
2. GET audit-logs/{id}.
   → Expected: 200; data._id matches; action/category/severity/createdAt present; actor/resource are objects; no sensitive key.
**Expected (overall):** Get-by-id returns the full, well-formed entry with no sensitive leak.
**Note:** PASSED — verified 2026-06-25. Read-only, no sa-plans dependency.

#### PARTNER_API_AUDIT_LOG_005
**Test Description:** Negative counterpart of _001 (audit-log list): eleven invalid pagination/filter inputs each rejected with 400 (never 5xx), plus a logically-empty-but-valid range handled gracefully. All cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/audit-logs with the param under test)
1. page=0 → **400** 'page must not be less than 1'.
2. page=-1 → **400** 'page must not be less than 1'.
3. limit=0 → **400** 'limit must not be less than 1'.
4. limit=-5 → **400** 'limit must not be less than 1'.
5. limit over max (999999) → **400** 'limit must not be greater than 100'.
6. page non-numeric ('abc') → **400** 'page must be an integer'.
7. Invalid severity ('bogus') → **400** 'severity must be one of'.
8. Invalid category ('bogus') → **400** 'category must be one of'.
9. Invalid actorType ('bogus') → **400** 'actorType must be one of'.
10. Bad dateFrom ('31-12-2026') → **400** 'dateFrom must be a valid ISO…'.
11. Bad dateTo ('not-a-date') → **400** 'dateTo must be a valid ISO…'.
12. Empty-but-valid range (dateFrom > dateTo) → handled gracefully (< 500; 200 empty, not an error).
**Expected (overall):** Every invalid pagination/filter → 400 (never 5xx); a valid empty range returns gracefully.
**Note:** PASSED. Enums: severity ∈ info/warning/critical; category ∈ SA_AUDIT_*; actorType ∈ sa-staff/impersonation/…

#### PARTNER_API_AUDIT_LOG_006
**Test Description:** Negative counterpart of _003 (audit-log export): seven invalid format/filter inputs, each rejected with 400 + a clear message (never 5xx). All cases run (failures collected).
**Test Steps:** (each case = one GET /v1/sa/audit-logs/export with the param under test)
1. Bogus format ('bogus') → **400** 'format must be one of'.
2. Invalid severity ('bogus') → **400** 'severity must be one of'.
3. Invalid category ('bogus') → **400** 'category must be one of'.
4. Invalid actorType ('bogus') → **400** 'actorType must be one of'.
5. Invalid retentionClass ('bogus') → **400** 'retentionClass must be one of'.
6. Bad dateFrom ('31-12-2026') → **400** 'dateFrom must be a valid ISO…'.
7. Bad dateTo ('not-a-date') → **400** 'dateTo must be a valid ISO…'.
**Expected (overall):** Every invalid export format/filter is rejected with 400 (never 5xx).
**Note:** PASSED. retentionClass enum ∈ standard/extended/permanent; format enum ∈ csv/json.
#### PARTNER_API_AUDIT_LOG_007
**Test Description:** Negative of _004 (get audit entry by id): invalid id is rejected (4xx, never 5xx).
**Test Steps:**
1. GET audit-logs/{ghost id}.
   → Expected: 404 'Audit log entry ... not found'.
2. GET audit-logs/{malformed id}.
   → Expected: 400 'Invalid id'.
**Expected (overall):** Non-existent id → 404, malformed id → 400; never 5xx.
**Note:** PASSED — verified 2026-06-25. Self-proving (endpoint returns not-found), no setup needed, no sa-plans dependency.

### API · PLAN_CATALOG

Requirement §13 (plan / catalog) rules on the sa-plans-api billing-plan catalog. Read-only: automation never publishes or archives a standard plan (on shared staging that replaces the live plan every partner registers on).

#### PARTNER_API_PLAN_CATALOG_001
**Test Description:** Requirement 13.4 (Plan & Catalog Activation Rule) as amended by PRD_CHANGES D7 (QA, 2026-11-26): at most one published plan per standard edition (starter, pro, enterprise) **and country** — in the SA catalog and in what the portal offers. A plan without `country` counts as Global. Custom plans are not checked.
**Setup (precondition):** SA token; the fixed Referral partner's portal session.
**Test Steps:**
1. `GET /sa-plans-api/v1/billing-plans?status=published` (all pages); count the standard plans per (edition, country).
   → Expected: ≤ 1 for each (edition, country); at least one standard plan present.
2. `GET /partner/portal/plans`; count the standard plans per (edition, country) — country read from the SA catalog by plan id.
   → Expected: ≤ 1 per (edition, country).
**Expected (overall):** one published plan per standard edition and country.
**Note:** PASSED 2026-11-04 under the old rule (starter 1, pro 1, enterprise 1). FAILED 2026-11-26 under the old rule (starter 3: VN, AQ, Global) → rule changed to per edition + country (D7) → PASSED 2026-11-26 (run_20261126_123812). Deliberately light (QA decision 2026-11-26 — the plan module is out of QA scope): what publishing a second plan does and the Custom half of 13.4 are not tested.
### API · E2E_REFERRAL

API twins of UI · E2E_REFERRAL (same numbers). File: `tests/blazeup/e2e/partner/test_referral_api.py`. Marked `e2e`.

#### PARTNER_API_E2E_REFERRAL_001
**Test Description:** A Referral partner from SA creation to its admin's 2FA-protected login, through the API: create → approve → invite an admin (pending activation, link mailed) → first login → TOTP enrolment → the next login asks for 2FA → the password is replaced. Since 2026-11-02 the first login needs the emailed activation link, so steps 4–7 are a manual test (BLOCKED here).
**Setup (precondition):** The QA approver (ADMIN2) is available (the creator cannot approve its own partner); otherwise BLOCKED.
**Test Steps:**
1. `POST /v1/sa/partners` with `type: referral`.
   → Expected: partner id; `status` pending; `type` referral; `tier` registered; inviting a user into it now → 409 (members join only an active partner).
2. The QA approver approves it; `GET /v1/sa/partners/:id`.
   → Expected: `status` active.
3. `POST /v1/sa/partner-users` (invite) with `role: admin` → pending activation, link mailed.
   → Expected: `role` admin; user `status` pending_activation; `activationEmailSent` true; `invitationExpiresAt` set; no password handed back; a login before activation is refused (4xx).
4. `POST /v1/partner/auth/login` with the temp password; `GET /v1/partner/auth/me`.
   → Expected: 200 with an `accessToken` (no 2FA yet); `/me` → `partnerId` = the new partner, `role` admin, `type` referral, `tier` registered, `mfaEnrolled` false.
5. `POST /v1/partner/auth/mfa/setup {method: totp}`; `POST /v1/partner/auth/mfa/totp/enroll` with a wrong code, then the current code.
   → Expected: setup returns `secret` + `uri`; wrong code → 400; right code → 2xx (204); `/me` → `mfaEnrolled` true, `mfaMethods` ["totp"].
6. Log in again; `POST /v1/partner/auth/mfa/verify` with a wrong code, then the current code (new 30 s window).
   → Expected: login → `mfaRequired` true, `method` totp, a `challengeToken`, no `accessToken`; wrong code → 401; right code → 200 with an `accessToken`.
7. `POST /v1/partner/auth/change-password` (temp → new); log in with each.
   → Expected: 2xx (204); the temp password is refused (4xx); the new one is accepted (answers the 2FA challenge).
**Teardown:** the partner is deleted (soft delete).
**Expected (overall):** a new partner admin can sign in, enrol TOTP, and from then on sign in only with the second factor.
**Note:** **Flow change 2026-11-02 (KYB/KYC onboarding, dev):** create partner (pending) → notification mail → SA approval (active) → members can be invited only now (inviting into a pending partner = 409) → each member is `pending_activation` and activates from the emailed one-time link (72 h). The token is in the mailbox only, so a fresh member's first login is a MANUAL test; steps 4–7 report BLOCKED until then (steps 1–3 run). Earlier: PASS 2026-10-26 (first run). The API lets an unenrolled admin in (step 4) — the forcing is done by the portal UI (twin TC). Whether the backend should refuse it is not asserted: the MFA policy is still open (OQ-14). UI twin: PARTNER_UI_E2E_REFERRAL_001. Renamed 2026-11-06 (E2E split by partner type): was PARTNER_API_E2E_PARTNER_ONBOARDING_003, TC 2061703 — now TC 2061701. Run 2026-11-07 (run_20261107_223628): steps 1–3 PASS, BLOCKED at step 4 as expected (emailed activation).

#### PARTNER_API_E2E_REFERRAL_002
**Test Description:** Referral journey through the API on the fixed Referral partner (`PARTNER_REFERRAL_*`): portal registration (deal type Referral) → SA approval → won → the run waits while provisioning goes `awaited` → `resolved` → attributed, on My Clients and the dashboard → a client payment accrues ONE commission (rate × amount) → the QA approver approves it → SA marks it paid → the partner's portal shows it paid. Its own new deal every run — unlike COMMISSIONS_PAYOUTS_025, which borrows an existing won deal to skip the wait.
**Setup (precondition):** Partner-portal API session as the Referral account (+ TOTP); its `partner.type` must be `referral` (else BLOCKED: wrong account). SA token + QA approver (ADMIN2). `SA_INTERNAL_API_KEY` set (the payment tool accepts only the internal `x-api-key`) — BLOCKED otherwise. The plan is the first one the portal offers (`GET /portal/plans`); the deal's currency follows it. Prospect data from `config/blazeup/config.yaml` → `e2e.deal` (estimated and actual ACV 1200, whole units of the plan's currency — `PRD_CHANGES_vi.md` D2); tenant admin from `PROVISION_ADMIN_*` (.env). Baseline: the partner dashboard (`pipeline`, `deals`, `clients`, `tier.arrCents`, `performance`).
**Test Steps:**
1. The partner registers a Referral deal on the portal API.
   → Expected: deal id; status `registered`; `dealType` = `referral`; `prospectName` and `estimatedAcvCents` echoed.
2. The deal is in the partner's pipeline (deal + dashboard).
   → Expected: portal deal `registered`; `convertedAcvCents` (USD) > 0; `pipeline.openCount` +1; `pipeline.openEstimatedAcvCents` + the deal's `convertedAcvCents` (±1).
3. The SA approves the deal (QA approver).
   → Expected: SA status `approved`; portal status `approved`.
4. The SA marks the deal won.
   → Expected: status `won`; right after the win `provisioningState` = `awaited` and `goLiveAt` empty; `actualAcvCents` as sent.
5. Wait until provisioning goes `awaited` → `resolved` (`GET /v1/sa/deals/{id}` every 30 s, up to 100 min); then the partner signs in to the portal API again (its access token lives < 1 h).
   → Expected: `provisioningState` = `resolved`; `wonTenantId`, `goLiveAt` and `commissionRate` stamped. The log records each state change and the minutes waited.
6. The tenant is attributed to the partner (SA ledger + My Clients).
   → Expected: an attribution with the tenant, the deal, status `active`, the deal's currency, `arrCents` = the won ACV; the portal client list holds the tenant.
7. The partner dashboard reflects the won deal.
   → Expected: `pipeline.openCount` back to the baseline; `deals.won` +1; `clients.activeTotal` +1; `tier.arrCents` + the won ACV.
8. Provisioning bills the tenant.
   → Expected: the tenant has ≥ 1 invoice (`GET /sa-tenants-api/tenants/{id}/invoices`).
9. A 1,200 USD client payment on the tenant (`POST /v1/sa/admin/test-payment-event`, `amountMinorUnits` 120000, invoice `qa-e2e-inv-<token>`).
   → Expected: 200; ONE commission row for the invoice: status `accrued`, the partner's `partnerId`, currency USD, `basisCents` 1200, `rate` = the deal's `commissionRate`, `grossAmountCents` = round(1200 × rate).
10. The QA approver approves it (the commission's chain pinned to the QA approver).
   → Expected: 2xx; status `approved`.
11. The SA marks it paid with a payment reference; the partner reads its ledger.
   → Expected: 2xx; status `paid`, `paymentRef` = the reference; the portal ledger (status=paid) holds the row with the same net amount; the portal `totalPaidCents` grows by that net amount.
**Teardown:** none on success — deal, tenant and commission stay on staging (`KEPT on staging (referral): …` in the log). A run that stops before Won rejects (registered) or marks lost (approved) the deal.
**Expected (overall):** a Referral partner's deal goes from registration to a paid commission, and every partner-facing total moves by exactly that deal.
**Note:** Rebuilt 2026-11-06 (E2E split by partner type; was PARTNER_API_E2E_DEAL_LIFECYCLE_002, same TC id 2061702): step 5 WAITS for provisioning (19–72 min on staging, 2026-11-02..16 — BUG-API-060) instead of failing after 90 s; the commission leg is split into steps 9–11 and runs with `SA_INTERNAL_API_KEY`. Step 8 soft-collects so a missing invoice (BUG-API-059: the SA invoice API answers 404) does not stop the commission leg. **Run 2026-11-16** (run_20261116_102151): FAILED on step 8 only — the SA invoice API answers 404 (BUG-API-059, soft-collected); every other step PASSES, the commission leg included: provisioning resolved after 71.7 min, the payment accrued commission `6afa87d33bc34d6a4b2815c5`, the QA approver approved it, SA marked it paid and the portal lists it paid (deal `6afa76da3bc34d6a4b2804fe` → tenant `000445`). Earlier runs: 2026-11-06 stopped by hand at 39 min, still `awaited` (it resolved at 48.2 min); 2026-11-07 (1) step 6 → 401 "Invalid or expired access token": the portal access token lives < 1 h and expired during the 58-min wait — since then the partner signs in again right after step 5 (the SA token lives 24 h); 2026-11-07 (2) (run_20261107_223628, resolved after 55.2 min) step 7 `tier.arrCents` did not grow at all for the INR deal (the tier is in USD) — it grew by the won ACV on 2026-11-16, so the cause is not known (not logged); step 8 then raised instead of soft-failing (fixed: it checks the status). The wait limit went 45 → 75 → 100 min as the delay grew (19–32 min on 2026-11-02..04, 48–58 min on 11-06..07, 72 min on 11-16 — BUG-API-060). UI twin: PARTNER_UI_E2E_REFERRAL_002.

### API · E2E_RESELLER

API twin of UI · E2E_RESELLER — kept as it was (renamed only, 2026-11-06) until dev's Reseller rework lands. File: `tests/blazeup/e2e/partner/test_reseller_api.py`. Marked `e2e`.

#### PARTNER_API_E2E_RESELLER_001
**Test Description:** Reseller journey through the API on the fixed Channel partner (`PARTNER_CHANNEL_EMAIL`): portal registration with the deal type the partner type fixes (Reseller) → SA approval → won (tenant provisioned + attributed) → the partner dashboard / My Clients reflect it → bill → payment → commission → paid. Every check compares API values with each other (dashboard vs deal, attribution vs win). Shared code: `tests/blazeup/e2e/partner/test_reseller_api.py` (`_api_journey`). Marked `e2e`: run only on request.
**Setup (precondition):** Partner-portal API session as the account (+ TOTP); its `partner.type` must be `channel` (else BLOCKED: wrong account). SA token + QA approver (ADMIN2). The plan is the first one the portal itself offers (`GET /portal/plans`) — the deal's currency follows it. Prospect data from `config/blazeup/config.yaml` → `e2e.deal` (estimated and actual ACV 1200, sent as whole units of the plan's currency — `PRD_CHANGES_vi.md` D2); tenant admin from `PROVISION_ADMIN_*` (.env), email plus-addressed per run. Baseline: the partner dashboard (`pipeline`, `deals`, `clients`, `tier.arrCents`, `performance`).
**Test Steps:**
1. The partner registers the deal on the portal API, with the deal type its partner type fixes.
   → Expected: deal id; status `registered`; `dealType` = `reseller`; `prospectName` and `estimatedAcvCents` echoed; currency recorded.
2. The deal is in the partner's pipeline (deal list + dashboard).
   → Expected: portal deal `registered`; `convertedAcvCents` (USD) > 0; `pipeline.openCount` +1; `pipeline.openEstimatedAcvCents` + the deal's `convertedAcvCents` (±1 cent: the dashboard sums unrounded conversions); `performance.dealsCount` +1.
3. The SA approves the deal (QA approver).
   → Expected: SA status `approved`; portal status `approved`.
4. The SA marks the deal won.
   → Expected: status `won`; `wonTenantId` stamped; `provisioningState='resolved'` (polled ≤ 90 s — it reads `awaited` right after the win); `actualAcvCents` as sent.
5. The tenant is attributed to the partner (SA ledger + My Clients).
   → Expected: an attribution with `clientTenantId` = the tenant, `dealId` = the deal, status `active`, `currency` = the deal's currency, `arrCents` = the won ACV (`actualAcvCents`, not converted); the portal client list holds the tenant.
6. The partner dashboard reflects the won deal.
   → Expected: `pipeline.openCount` / `openEstimatedAcvCents` back to the baseline; `deals.won` +1; `clients.activeTotal` +1; `tier.arrCents` + the won ACV.
7. Provisioning bills the tenant.
   → Expected: the tenant has ≥ 1 invoice (`GET /sa-tenants-api/tenants/{id}/invoices`); billing-tenant status recorded.
8. Payment → commission accrues → SA approves → marks paid → portal shows it paid.
   → Expected: the payment event is accepted; a commission row accrues for the deal; SA approve + mark-paid answer 201; the portal `totalPaidCents` grows by the commission amount.
**Teardown:** none on success — the deal and its tenant stay on staging (`KEPT on staging (Reseller): deal … → tenant …` in the log). A run that stops before Won rejects the deal.
**Expected (overall):** a partner deal goes from registration to a paid commission, and every partner-facing total moves by exactly that deal.
**Note:** Renamed only 2026-11-06 (E2E split by partner type; was PARTNER_API_E2E_DEAL_LIFECYCLE_001, TC 2061701 — now TC 2061901); kept as it was until dev's Reseller rework lands, not re-run since. **Run 2026-11-04** (run_20261104_153318, after the D2 change): FAILED, but on two new causes before the D2 steps — Channel (_001): register → 403 "The partner is not enabled to register reseller deals." (`capability_required`; new reseller-qualification capability, not enabled on the shared Channel partner); Referral (_002): provisioning stays `awaited` (> 5 min, no `provisioningError`), so the tenant never reaches My Clients. API _002 step 4 stored `actualAcvCents` 1200 (the D2 fix). Changed 2026-11-03: amounts are whole units of the plan's currency, never converted (team decision, `PRD_CHANGES_vi.md` D2) — the ACV is sent as 1200 (was 120000 "cents"); step 5 expects the attribution in the deal's currency with `arrCents` = the won ACV; step 6 expects `tier.arrCents` + the won ACV. BUG-API-055 / 056 are not bugs. Not re-run since the change. Previous run 2026-10-26 (deal `6adecc7945ad682428b6ddd8` → tenant `000399`): steps 1–4 PASS. Failed on — (a) step 5: the attribution stores the INR minor units as USD (`arrCents` 120000, `currency` USD) where the won ACV is ₹1,200 ≈ $12.63 (1263 cents) — **BUG-API-055**; (b) step 6: `tier.arrCents` grows by the same 120000, so T12M ARR jumps by $1,200 — **BUG-API-056**; (c) step 7: no invoice for the new tenant — **BUG-API-057**. Step 8 is BLOCKED: `POST /v1/sa/admin/test-payment-event` ("[TEMPORARY TEST TOOL]") answers 403 "This api only for backend communication" for an SA token, and no other payment trigger exists. Changes 2026-10-26: the deal is registered with the deal type the partner type fixes (was always `referral` before, which the API accepted from a Channel partner); step 2's pipeline total allows ±1 cent of conversion rounding. Data: the portal offers only INR plans, so the deal is INR. UI twin: PARTNER_UI_E2E_RESELLER_001.

