# TahiAN status record (Phase 3 checkpoint)

Legend: **Done+tested** = built and covered by automated tests that were actually run (details in §2).
**Partial** = part exists. **Not started** = not built. "Needs your PC" = could not be checked in the build environment (§2).

## 1. Requirement status

| Requirement | Status | Notes |
|---|---|---|
| Three-stage workflow, no Cutting/Sewing/Fitting | Done+tested | `in_progress`, `ready`, `claimed` in database rules, code and screens. Migration 002 converts an existing database and keeps history (see DATABASE-SETUP.md). |
| FR-01 Login, roles, logout, CSRF, hashed passwords | Done+tested | Owner, Staff, Tailor. Logout is POST. |
| FR-02 / NFR-03 Permissions on the server | Done+tested | Every route checks the role; per-action rules below. A Tailor gets 403 on customers, payments, inventory, tailors, reports. |
| FR-03–FR-05 Customers, measurements | Done+tested | Search, newest first, bulk customers, edit. Measurement history (new version per change, never overwritten). Order measurements are copies by reference to the exact version used. Other/Custom garment supported. |
| Customer registration redirects | Done+tested (server) / Needs your PC (feel) | Dashboard and Customers → new profile; Create Order → customer auto-selected and the form keeps its progress. |
| FR-06–FR-08 Orders, quantity, Rush, due date, Leave Unassigned | Done+tested | Due date cannot be before the order date. |
| Payments (initial, partial, full), history, balance | Done+tested | Overpayment refused (row locked). Payment kind derived automatically. Demo "reset payment" removed. Claiming never marks an order paid. |
| US-09 / FR-17 Claim with unpaid-balance warning | Done+tested | Warning screen, explicit confirmation, claim date saved. |
| US-03 / FR-10 Assign / reassign tailor | Done+tested | **Owner and Staff** (approved in Phase 3), active tailors only, never on Claimed orders; Tailors refused. Inactive tailors stay on their old orders. Rush changes stay Owner-only. |
| Manage Tailors (Owner) | Done+tested | Add, edit, activate/deactivate, link a login account. |
| FR-11 Kanban (3 columns) | Done+tested | Instant search while typing, Rush first then earliest due in In Progress and Ready, newest claim first in Claimed. Drag-and-drop was driven in headless Chromium and moved a card; please also try it on your own browser. |
| Tailor workspace | Done+tested | Own orders only, measurements, instructions, one button: Mark Ready for Pickup. Phone layout checked in headless Chromium at 390 px. |
| Job slip | Done+tested (content) / Needs your PC (print) | Logo, order, customer, garment, quantity, measurements, tailor, dates, notes, payment info, A5 print CSS. **QR is a placeholder box that says "QR code not available yet"; it does nothing.** |
| US-05 / FR-13–FR-15 Inventory | Done+tested | Add, restock, adjust (reason required), search, category and Low Stock Only filters, red/amber rows, stock history with user and time. No negative stock. |
| FR-13 Material allocation / deduction | **Not started (open)** | Stock is never reduced automatically. `order_materials` exists only as a foundation. Needs the client's rules (which material, how much per garment). Adjust → "Material Used" records usage by hand. |
| US-10 / FR-18 Reports, CSV export | Done+tested | Owner only. Cash/GCash from recorded payments by payment date; Claimed Orders by claim date; Today / Last 7 / Last 30 Days / Custom (max 92 days). CSV matches the screen. See PHASE3-REPORT.md. |
| Dashboard on real data | Done+tested | Uses the three stages. Cash/GCash totals and richer figures belong to Reports. |
| Global search | Done+tested | Header search: customers, orders, materials (+ tailors for the Owner). Tailors only find their own unfinished orders. No money in results. |
| US-06 / FR-16 SMS | **Not started** | Needs provider, credentials, consent. Simulated messages must be labelled as simulated; real SMS must never go to demo customers; an SMS failure must never block a stage update. |
| QR completion | **Not started** | Will call the same `change_stage()`. |
| FR-12 / NFR-05 Offline sync | **Not started** | The `request_id` repeat protection exists; queueing and conflict handling do not. |
| Smoother navigation (no page flash) | Not started | Optional. |

## 2. What was actually tested

- **137 automated tests passed** in the build environment (Phase 3). The Phase 2 list below still applies; Phase 3 added tests for Reports, CSV, global search, Staff assignment, Rush sorting and adjustment reasons. Details: PHASE3-REPORT.md §7.
- Tests ran with pytest and the Flask test client against a real PostgreSQL 16 server loaded with the project's `schema.sql` + `seed.sql`
  (Phase 2 alone: 108 tests: accounts, dashboard, customers, orders, payments, stage rules, Manage Tailors, inventory).
- **Migration 002** was run on a database built from the *old* schema (verify: 26 PASS before, 29 PASS after), run a second time (safe), and the
  result was compared with a fresh `schema.sql` + `seed.sql` install: identical structure.
- `database/verify.sql`: 29 of 29 PASS after the tests (the tests remove their own rows).
- `scripts/check_css_classes.py`: 0 missing classes.
- **Headless Chromium (desktop 1440 px and phone 390 px)**: 19 pages opened as Owner, Staff and Tailor: no JavaScript errors, no sideways scrolling.
  Clicked through Add Material, Adjust and "Mark ready" and confirmed the database changed. Test data was removed afterwards.
- A search of the running code (Python, HTML, JavaScript) finds **no** Cutting, Sewing or Fitting. The words remain only in the migration scripts,
  the audit columns/comments in the schema and seed, this documentation, one test that proves they are absent, and the marketing sentence on the
  login page ("from the first fitting to pickup day"), which is ordinary English and not a stage.

**NOT tested here — please check on your PC (see MANUAL-CHECKLIST.md):**
- The real `psycopg` driver on Python 3.14 / Windows. The build environment used a stand-in that talks to PostgreSQL through libpq, with the same SQL.
  Every query uses positional `%s` placeholders. If `pip install -r requirements.txt` or the first page fails, send the error text.
- Real Chrome/Edge/Safari behaviour, real touch drag-and-drop, printing the job slip to paper/PDF, a real phone, HTTPS.
- `python app.py` on Windows (the file keeps your `__main__` block).

## 3. Decisions for the group / client to approve

1. **Three stages replace Cutting/Sewing/Fitting** (your instruction). Old history is kept in audit-only columns. The SRS and diagrams are outdated on this point.
2. **Who may do what.** Tailor: only own orders, only In Progress → Ready. Staff: customers, orders, payments, inventory, assigning/reassigning tailors, any one-step stage move **except undoing a claim**. Owner: everything, including undoing a claim, Rush changes after creation, Manage Tailors and Reports. Tailors cannot claim or assign.
3. Payment kind (down payment / partial / full) is worked out from the amount, not chosen by the user.
4. Changing measurements in an order creates a **new current version**; unchanged numbers reuse the existing record.
5. A customer's type (individual/bulk) is locked once the customer has orders.
6. **Added feature, with reason:** Manage Tailors can link a tailor to a login account. Without it a Tailor cannot sign in to see their own orders.
7. The demo "Notify" button was dropped (no SMS exists yet; a fake button would mislead).
8. The Kanban Claimed column shows the 40 most recent claims to stay fast; older claims are on the Orders page.
9. Material deduction rules (see above) and offline sync scope still need the client.
10. The Use Case Diagram's generalization arrows would give Tailors Staff functions; the code follows the written requirements instead. The Class Diagram and ERD do not show `order_stage_logs`, `is_rush`, `payment_kind`, the legacy audit columns, etc. The diagrams need updating.

## 4. Known limitations

- Single-shop scale: pages list 25 orders at a time; no export yet.
- Tailors who change page rapidly on a very slow connection may see a "page out of date, reload" message when two people move the same order (this is the stale-update protection working).
- Demo date mode (`DEMO_DATE`) shows a banner; leave it empty for real use.
- SMS, QR, offline sync, Reports, CSV, global search and material allocation: see §1.

## 5. External dependencies still needed

SMS provider, credentials, credits, test recipient and customer consent. HTTPS hosting for real use and for phone QR scanning.
