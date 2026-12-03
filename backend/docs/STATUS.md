# TahiAN status record (Phase 1 checkpoint)

## 1. Requirement status

Legend: **Done+tested** = built and tested in this checkpoint. **Partial** = some of it exists. **Not started** = planned phase shown.

| Requirement | Status | Notes |
|---|---|---|
| FR-01 Login / session role / logout | Done+tested | Username + password, PBKDF2 hashes from the verified seed, signed session cookie, POST logout. |
| FR-02 / NFR-03 Role permissions on the server | Partial | Owner/Staff/Tailor checked on every page. Owner-only Reports and Manage Tailors enforced (403 for others). Per-action rules (assign tailor, claim, stage update) are added with those features. |
| NFR-03 Hashed passwords | Done+tested | Hash only in database; test confirms the password is not stored. |
| CSRF protection | Done+tested | All POSTs. Logout and login included. |
| Secure account provisioning | Done+tested | `scripts/create_user.py`; no public registration exists. |
| Shared header/sidebar templates | Done+tested | One layout for all pages. Navigation without page flash (HTMX) is **Phase 5, not done**. |
| Dashboard on PostgreSQL | Done+tested (figures) | Counts, ready-balance total, low stock, recent orders, pickup list match the verified database. Some links lead to pages not built yet. |
| FR-11 Tailor workspace | Partial | Read-only list of the tailor's own active orders. Measurements display and stage updates: Phase 4. |
| US-01/US-02, FR-03–FR-05 Customers and measurements | Not started | Phase 2 |
| US-07, FR-06–FR-08, quantity, Rush (US-08, FR-09) | Not started | Phase 2 |
| US-03, FR-10 Assign / reassign tailor | Not started | Phase 2 (Owner only) |
| US-04, FR-11 Stage updates, stage history | Not started | Phase 2 / 4 |
| US-05, FR-13–FR-15 Inventory, stock log | Not started | Phase 2 |
| US-09, FR-17 Claim with unpaid-balance warning | Not started | Phase 2 |
| US-10, FR-18 Reports and CSV | Not started | Phase 3 |
| US-06, FR-16 SMS | Not started | Phase 4; needs provider approval (see §3) |
| FR-12 / NFR-05 Offline sync | Not started | Phase 4, only if the requirement stays |
| QR completion, job-slip layout fixes | Not started | Phase 5 / Phase 2 |
| Global search | Not started | Phase 3 |

## 2. Database

The verified Version 1 schema was used **unchanged**. In a throwaway PostgreSQL 16 server, `schema.sql`, `seed.sql` and `verify.sql` ran successfully
(26 of 26 PASS) before and after all tests. **No migration was needed for Phase 1.** One optional, non-destructive script is provided
(`001_optional_app_role.sql`, limited login). It was tested: the limited login can read/insert/update, and DELETE and DROP are refused.

## 3. Inconsistencies found between sources (for your approval)

1. **Production stages.** SRS (AC-04.1, FR-11) lists Cutting, Sewing, Fitting, Ready; the frontend had three visual columns. The database keeps all stages
   (plus `claimed`); the Kanban groups the first three under In Progress. Please confirm with the client.
2. **Use Case Diagram.** Its generalization arrows (Manager inherits Tailor, Tailor inherits Staff) would give Tailors all Staff functions.
   The requirements say Tailors must not see customers, finances or inventory management. The code follows the requirements. The diagram needs updating.
3. **Who sets the due date and Rush flag.** SRS/US-08 says the Manager; staff create the order. Needs a decision (current plan: Staff may enter a due date at creation, Owner may change it and set Rush).
4. **Who may claim an order.** SRS says Staff; database notes say Staff/Owner confirmation pending.
5. **Class Diagram and ERD** do not show `order_stage_logs`, `notification_logs`, `order_materials`, `orders.is_rush`, the garment-type/category/size fields on measurements, `payment_kind`, `recorded_by`,
   or `stock_logs.reason/order_id`. The ERD column `orders.sms_notified` was replaced by notification records (the status is derived, not a second flag). The Class Diagram calls the role "Manager"; the database stores `owner`.
6. **Measurement fields.** SRS uses leg opening; the Agile exercise lists inseam. The database has both.
7. **Agile document vs SRS.** US-04's acceptance criteria say "staff … one click" while the story says tailor; US-03 says "staff member" where the SRS says tailor; US-06 says "text or notification" while the SRS says SMS; US-07 criteria mention storing the remaining balance per payment, but the database derives it (no stale value possible).
8. **Material deduction (FR-13).** The SRS says deduct on assignment; no garment-to-material quantities exist. Needs client rules before it is built (see DATABASE-SETUP.md).
9. **Offline sync (FR-12).** Needs a decision on whether it stays in scope; it is a substantial separate feature.
10. **Demo vs real date.** Seed data is fixed to 2026-10-28. With the real date all active demo orders show as overdue, which is correct. Use `DEMO_DATE=2026-10-28` in `.env` for screenshots and demos.

## 4. External dependencies still needed

SMS provider choice, credentials, credits, test recipient and customer consent. HTTPS hosting for real use and for phone access to QR links.
