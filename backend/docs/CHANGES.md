# Files added, modified and removed (Phase 2)

Starting point: your Phase 1 project (with your local `app.py` `__main__` block, `requirements.txt` and `.env.example`, all kept).

## Added
- **Database:** `database/migrations/002_three_stage_workflow.sql`, `database/migrations/002_verify.sql`
- **Python:** `rules.py` (all form checks), `measurements.py` (versioned measurements), `payments.py` (balance, add payment), `production.py` (stage rules and `change_stage()`),
  `views/customers.py`, `views/orders.py`, `views/kanban.py`, `views/tailors.py`, `views/inventory.py`
- **Templates:** `customers.html`, `customer_profile.html`, `orders.html`, `order_new.html`, `order_detail.html`, `job_slip.html`, `kanban.html`, `tailors.html`, `inventory.html`,
  `_customer_modal.html`, `_garment_picker.html`, `_measure_inputs.html`
- **Tests:** `tests/test_customers.py`, `test_orders.py`, `test_production.py`, `test_inventory.py`
- **Docs:** `docs/MANUAL-CHECKLIST.md`

## Modified
- `database/schema.sql`, `seed.sql`, `verify.sql`: three-stage rules, legacy audit columns, 29 checks (for fresh installs only; an existing database uses migration 002).
- `app.py` (new blueprints, template filters; your `__main__` block kept), `helpers.py` (stage labels, `inches`, `cust_id`, `stock_status`), `views/dashboard.py`, `views/tailor_work.py` (rewritten),
  `views/coming_soon.py` (only Reports remains).
- `templates/_macros.html`, `layout.html`, `dashboard.html`, `tailor_work.html`; `static/app.js` (`postForm`, `measurementForm`).
- `scripts/check_setup.py` (checks the workflow migration), `tests/conftest.py` (cleanup fixture and helpers).
- `README.md`, `docs/STATUS.md`, `docs/DATABASE-SETUP.md`, `docs/PROJECT-GUIDE.md`.

## Removed
- The "coming soon" placeholders for Orders, Kanban, Customers, Tailors and Inventory.
- Prototype features: the demo payment reset, the demo "Notify" button, localStorage data. Nothing from the old Cutting/Sewing/Fitting workflow remains in the running app.

## Not changed
`static/tahian.css` (generated; not rebuilt, no new classes), the Charcoal & Amber design, `requirements.txt`, `.env.example`, `database/migrations/001_optional_app_role.sql`.
