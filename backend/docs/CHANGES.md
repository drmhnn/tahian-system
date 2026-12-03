# Files added, modified and removed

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
