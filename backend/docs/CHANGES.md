# Files added, modified and removed

## Phase 5 (from the clean Phase 4 project you uploaded; it was byte-for-byte the build I had tested)

**Added**
- `icons.py` (icon drawings + `fill_icons()`, runs in `after_request`)
- `tests/test_qr.py`, `tests/test_icons.py`
- `docs/QR.md`, `docs/PHASE5-REPORT.md`

**Modified**
- `helpers.py` (`qr_svg()`), `config.py` + `app.py` (`APP_BASE_URL`, icon hook), `requirements.txt` (`segno`), `.env.example`
- `views/orders.py` (`/o/<id>` scan route, slip data), `views/tailor_work.py` (`/my-work/<id>`, one order)
- `templates/job_slip.html` (QR, compact one-page print layout), `templates/tailor_work.html` (one-order view), `templates/dashboard.html`, `templates/orders.html` (shared row click)
- `static/app.js` (row-click handler, draws only icons still empty), `tailwind/styles.css` + `static/tahian.css` (fonts `font-display: block`, the only change to the stylesheet; 0 missing classes)
- `tests/test_dashboard.py`, `tests/test_orders.py`
- `README.md`, `docs/STATUS.md`, `docs/DATABASE-SETUP.md`, `docs/PROJECT-GUIDE.md`, `docs/MANUAL-CHECKLIST.md`

**Removed:** nothing. **Not changed:** database (no migration), `seed.sql`, `verify.sql`, SMS rules, design.

## Phase 4 (from the clean Phase 3 project you uploaded; it was byte-for-byte the build I had tested)

**Added**
- `sms.py` (pickup SMS: message, simulation, Semaphore call, statuses, retry)
- `database/migrations/003_pickup_sms.sql`, `database/migrations/003_verify.sql`
- `scripts/retry_sms.py`, `scripts/send_test_sms.py`
- `tests/test_sms.py`, `tests/test_offline.py`
- `docs/SMS.md`, `docs/OFFLINE.md`, `docs/MATERIALS.md`, `docs/PHASE4-REPORT.md`

**Modified**
- `production.py` (`change_stage()` writes the SMS record in the same transaction and sends after the commit)
- `views/orders.py` (Most urgent sort, Rush-only filter, sort labels, SMS status on Order Details, `retry_sms` route, JSON answer for the offline queue)
- `templates/orders.html` (Rush only toggle, sort labels), `templates/order_detail.html` (Pickup SMS status and Retry), `templates/tailor_work.html` (offline queue)
- `templates/_header.html`, `static/app.js` (Ctrl+K / Cmd+K)
- `config.py`, `.env.example` (SMS settings), `database/schema.sql` (`notification_logs`), `scripts/check_setup.py`
- `tests/test_orders.py`, `tests/test_search.py` (new tests)
- `README.md`, `docs/STATUS.md`, `docs/DATABASE-SETUP.md`, `docs/PROJECT-GUIDE.md`, `docs/MANUAL-CHECKLIST.md`

**Removed:** nothing. **Not changed:** `static/tahian.css` (0 missing classes), `requirements.txt` (no new package; the standard library is used for the HTTP call), design, `seed.sql`, `verify.sql`.

## Phase 3 (from the Phase 2 ZIP you uploaded; that ZIP was byte-for-byte the build I had tested)

**Added**
- `views/reports.py` (Reports page, `build_report()`, CSV export)
- `views/search.py` (`/search.json` for the header search)
- `templates/reports.html`
- `tests/test_reports.py`, `tests/test_search.py`
- `docs/PHASE3-REPORT.md`

**Modified**
- `app.py` (registers `reports` and `search`; the placeholder pages are gone)
- `views/kanban.py` (sort rules; search moved to the browser; card list for the search), `templates/kanban.html` (instant search, tailor controls for Staff, payment link)
- `views/orders.py` (Staff may assign; Order Details gets the tailor list for Owner and Staff), `templates/order_detail.html` (`?pay=1` opens the payment window; Change tailor for Staff), `templates/orders.html` (clickable rows)
- `views/inventory.py` (newest first; reason must match direction), `rules.py` (`ADJUST_REASONS` is now two lists), `templates/inventory.html` (adjust window shows the right reasons)
- `templates/_header.html` (search box), `static/app.js` (`globalSearch()`)
- Tests: `test_orders.py`, `test_production.py`, `test_inventory.py` updated for the new rules
- `README.md`, `docs/STATUS.md`, `docs/DATABASE-SETUP.md`, `docs/PROJECT-GUIDE.md`, `docs/MANUAL-CHECKLIST.md`

**Removed**
- `views/coming_soon.py`, `templates/coming_soon.html` (Reports was the last placeholder)

**Not changed:** the database (no migration), `static/tahian.css` (no new classes were needed; the CSS check shows 0 missing), `requirements.txt`, `.env.example`, design.

## Phase 2 (earlier)

Added: the migration scripts, `rules.py`, `measurements.py`, `payments.py`, `production.py`, views for customers/orders/kanban/tailors/inventory, their templates and tests.
Modified: schema/seed/verify (three stages), `app.py`, `helpers.py`, dashboard and tailor workspace, shared templates, `static/app.js`, `scripts/check_setup.py`.
Removed: placeholder pages for Orders, Kanban, Customers, Tailors, Inventory; prototype demo features (payment reset, Notify button, localStorage).
