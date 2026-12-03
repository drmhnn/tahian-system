# TahiAN database foundation — v1

Local development only. The existing `tahian_db` database is the target. This package creates tables and fictional seed data; it does not yet implement the Flask application. No frontend files are changed.

## Setup in pgAdmin 4

1. Keep the original frontend archive backed up. Extract this ZIP into your project root, preserving the `database/` folder. The README may be kept as `DATABASE-SETUP.md` so the existing project README is not overwritten.
2. Expand Servers > your PostgreSQL server > Databases. Right-click `tahian_db` and open Query Tool. Confirm the selected database is `tahian_db`.
3. Open `database/schema.sql` with the Query Tool's Open File button (or paste the whole file). Execute the entire file with F5, with no text selected. Wait for the Messages tab to show successful completion. Refresh Schemas > public > Tables: there should be 11 tables.
4. Open `database/seed.sql` in a new Query Tool for `tahian_db`. Execute the entire file once. It refuses to seed if any target tables already contain data.
5. Open `database/verify.sql` in a new Query Tool for `tahian_db`, execute it, and check the Data Output tab. Immediately after the seed, all 26 rows should say PASS. Send any error text before re-running a script. If a Query Tool connection reports an aborted transaction, execute `ROLLBACK;` before retrying. Do not drop tables or run this on a live shop database.

These scripts use standard PostgreSQL syntax and require no extensions. They were statically reviewed here, not executed against a PostgreSQL server. The verification script is the first actual database execution check on your computer. No passwords for your PostgreSQL server are needed in this package.

## Demo accounts (only after Flask login is implemented)

| Username | Role |
|---|---|
| demo_owner | owner |
| demo_staff | staff |
| demo_tailor | tailor |
| demo_tailor2 | tailor |

All four have the local-demo-only password `TahiAN-demo-2026!`, stored in the database as separately salted PBKDF2-SHA256 hashes. Flask should use Werkzeug `check_password_hash`. Disable/remove the demo accounts before real deployment and provision accounts securely. Never reuse this known password for production. The `postgres` database login is separate from these application accounts. Do not send real SMS to the synthetic phone numbers; default to disabled or a sandbox provider for all demos.

## Tables and decisions

The original ERD contributes eight tables: users, customers, tailors, measurement_records, orders, payments, inventory_items and stock_logs. The three additions are order_stage_logs, notification_logs and order_materials.

- Numeric primary keys are permanent; render them in the UI as C-0001, T-0001, M-0001, ORD 1043, INV-001. Order IDs start at 1039, with demo order 1043 last; next order is 1044. IDs can have gaps, which is normal.
- `owner` means Manager / Owner. Staff and Tailor are separate roles. A tailor roster entry optionally links to one user account via `tailors.user_id`. Flask must check that linked accounts have the Tailor role and that both the account and tailor are active. Owner alone reassigns active jobs. Tailors only access their own orders, never sales reports. Staff/Owner claiming and assignment-at-creation permissions need stakeholder confirmation; enforce them on the server.
- **Working scope choice:** preserve the SRS stages cutting, sewing, fitting, ready, plus claimed for fulfillment. Group cutting/sewing/fitting into the existing In Progress Kanban column and show the detailed stage on the card. This retains the three-column layout without silently dropping SRS requirements. Confirm with the group/client/instructor before changing the documented workflow; if they approve the simpler three-status workflow, revise the constraint and implementation together before loading real data. QR completion should not skip required intermediate stages unless authorized by the agreed workflow.
- Rush is included to cover US-08. Sort active jobs by rush and deadlines; claimed jobs by most recent claim date. Unassigned is a nullable tailor, not a production stage.
- Measurements use the source's upper/lower fields plus SRS leg opening and Agile inseam, with `hips` matching the frontend's Hip. Lower-body Length maps to `pants_length`; upper-body Length maps to `length`. Numeric measurements use inches, with positive values up to 100 (matching the frontend's limit). Other/custom garment names can be stored as text; upper/lower/both is supported. Confirm required fields with the client. A new measurement version must be inserted, not overwrite past values. In a transaction lock the customer, clear the old current flag for that garment/size, and insert a new row. An order references its immutable measurement version, with a composite foreign key preventing another customer's measurement from being attached. Flask must also match the garment and size as applicable. The optional size label is a foundation for bulk sizes; the current design supports one linked measurement record per order, not multi-size allocation quantities in a single order. Confirm that workflow before extending it (or record separate orders per size if approved). No unsupported bulk measurement feature is claimed complete.
- New orders have a known price, positive quantity and order date. No real or incomplete prototype/localStorage records are imported. All seeded names, contact numbers, prices, dates and histories are synthetic, including familiar order IDs. Legacy records with unknown prices/payment dates would require a separate reviewed migration; never convert missing data into zero or invent real dates.
- Payment amounts are decimal, not float. `payment_kind` describes down payment, subsequent partial, or full settlement. Flask checks that payment kind matches remaining balance and prevents overpayments by locking the order row (`SELECT ... FOR UPDATE`) before checking and inserting payments in one transaction. Balance and paid status are derived from total minus recorded payments; no separate mutable balance. Claims with a balance require explicit warning/confirmation, not auto-payment.
- Stock status: zero = Out of Stock; positive at or below threshold = Low Stock; above threshold = In Stock. Meters can use decimals; pieces and spools must be whole. Seed opening stock is logged, too. Flask locks inventory rows and changes quantities and stock logs in one transaction; verify unit rules for movements and allocation quantities. Material allocation is represented, but deduction is not automatic: record explicit quantities, check available stock and prevent double deduction in a transaction. Confirm when/how the shop records consumption before implementing FR-13.
- Stage history stores old/new stage, actor, timestamp, optional unique client request UUID. Flask must check permitted transitions, claim dates, authorization, expected current stage and repeated request IDs in one transaction. Offline synchronization needs actual queue/reconnect/conflict handling and tests; a UUID column alone does not implement it.
- Notifications are per ready event and attempt. The status differentiates provider acceptance, actual delivery, failure, unknown and simulated results. Derive the ERD's `sms_notified` indicator from verified results rather than maintain a second mutable flag. Do not send upon seed, every stage change, repeated scan, or opening a URL. A future Flask worker/service must safely claim pending attempts, prevent duplicate sends, distinguish ambiguous provider outcomes and retry appropriately. Actual SMS requires an approved provider, credentials, test recipient and consent. No provider behavior is implemented here.
- Reports and dashboard use queries over these tables. No separate dashboard, reports, or QR table is needed. QR contains an authorized order link and opens a confirmation page; a GET must not mutate state. The phone must be able to reach the server; use HTTPS in deployment. Add QR after core authentication and production update logic is tested.
- Use Asia/Manila business dates. The demo seed is deliberately fixed to October 28, 2026, to support reproducible screenshots and tests. Production defaults use real dates. Set a clearly labeled demo report date or custom date filter for the demo; do not silently hardcode the production clock.

## Expected demo results

5 customers, 5 orders, 5 payments, 8 inventory items, 3 tailor roster entries, 4 app accounts. The active orders are 1041–1043. ORD 1043 price PHP 2,800, paid PHP 1,500, balance PHP 1,300. Total outstanding PHP 2,800. On 2026-10-28, collected PHP 3,300 (Cash PHP 1,500; GCash PHP 1,800). Three positive low-stock materials and one out of stock. No notification attempts or material allocations.

## Backend handoff

Use the latest supplied Charcoal & Amber frontend, not an older prototype. Keep the existing layouts and official Morsons branding, solid charcoal sidebar, white header, amber controls, subtle linen workspace texture, Plus Jakarta Sans headings and Inter body. Replace localStorage simulation with real server-side validation, sessions, CSRF protection, SQL parameters, authorization and transactions; keep shared Jinja templates and clean custom CSS, preserving required compiled Tailwind. Do not remove generated CSS without a working replacement. Use a least-privilege database app role rather than `postgres` in real deployment; keep credentials in local environment variables (never commit secrets).

Carry forward the nine frontend observations: customer redirects except Create Order auto-selection, custom garments, keep unassigned, print job-slip layout and real notes, verify Owner-only reassignment, Kanban sorting, simpler inventory labels, retain threshold behavior, readable CSV. Restore quantity input, add Rush, and implement a restricted mobile Tailor workspace. Remove demo reset actions. QR, real SMS and offline sync remain separate work items until prerequisites are met; Excel export and partial navigation are optional enhancements, not substitutes for the required CSV and core functionality. Maintain an issue/approval record and revise diagrams/requirements when decisions are approved. No runtime acceptance testing or backend integration has been completed by this database package.

## Source basis

- TahiAN SRS, 22 November 2026, sections 3–6 (user stories, ACs, FRs, NFRs), ERD and DFD.
- Week 3 Group Exercise and Assessment, Exercises 4–6 (Agile stories, acceptance criteria, product backlog).
- Supplied latest `tahian-system(2).rar` frontend, inspected shared `app.js`, `create-order.html`, `order-detail.html` and `production-kanban.html`.
- Current conversation's proposed workflow decisions, which remain subject to stakeholder approval where noted.
