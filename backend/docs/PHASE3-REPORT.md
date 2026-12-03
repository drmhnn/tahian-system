# TahiAN Phase 3 report

Baseline: the Phase 2 ZIP you uploaded. Workflow unchanged: In Progress → Ready for Pickup → Claimed.

## 1. The seven Phase 2 corrections

| # | Correction | Status | How |
|---|---|---|---|
| 2.1 | Instant Kanban search | Done, browser-tested | All cards are already on the page. `board()` in `kanban.html` hides cards that do not contain the typed text ("ord 1042 customer name"). No server request, no Enter. Works with the tailor chips (the chips keep the typed text in the address), column counts and the "x of y" counter update, drag-and-drop unchanged. The Claimed column loads only the 40 newest claims, so search covers those; older ones are found with the Orders page or the header search. |
| 2.2 | Rush sorting | Done, tested | `views/kanban.py`: In Progress and Ready use `is_rush DESC, due_date NULLS LAST, order_id`. Claimed: `claimed_date DESC`, then the time of the "claimed" history row, then `order_id DESC`. Sorted by SQL on every page load, so it is right after moves and refreshes. |
| 2.3 | Payment window from the unpaid warning | Done, browser-tested | The warning link goes to `/orders/<id>?pay=1`; `order_detail.html` opens the existing Record Payment window when `pay=1` and a balance exists. Same form, same route. Nothing is recorded or claimed automatically. |
| 2.4 | New inventory items first | Done, tested | `ORDER BY item_id DESC` (the id grows with every new material). No new column. Search, filters, status and actions unchanged. |
| 2.5 | Reasons by direction | Done, browser- and unit-tested | Increase: Restock / Purchase, Returned material, Stock correction, Other. Decrease: Material used, Damaged material, Missing material, Stock correction, Other. The window offers the list that fits the typed quantity; the server checks the reason against the same lists. Old stock log rows are untouched. **Migration review: none needed** (`stock_logs.reason` has no list constraint). |
| 2.6 | Staff assign / reassign | Done, tested | `orders.assign` allows Owner and Staff; Kanban card, Order Details and Create Order show the control to both. Tailors get 403. Claimed orders are refused. Rush stays Owner-only; Manage Tailors stays Owner-only. A test confirms assigning adds no payment, stock, notification or stage-history rows. |
| 2.7 | Clickable order rows | Done, browser-tested | One `onclick` on the row; it ignores clicks on links, buttons, inputs, selects and labels. The ORD link stays for the keyboard. |

## 2. Reports (Owner only)

Layout follows the original `reports.html`: heading and period buttons, four cards (original order: Claimed Orders, Cash, GCash, Total Collected), Claimed Orders per Day chart (CSS bars, no chart library), Claimed Orders by Garment, Outstanding Balance, Payments Received. Colours: green Cash, blue GCash, neutral Claimed, charcoal Total.

Rules (`views/reports.py`):
- **Money** comes only from the `payments` table. Each payment is one row and is counted once, on its own `payment_date`. Cash = method Cash, GCash = method GCash, Total = their sum. Order prices are never used for money received.
- **Claimed Orders** = orders in stage `claimed` whose `claimed_date` is in the period (an order paid earlier, or created before the period, still counts on its claim day; un-claimed orders have no claim date and drop out).
- **Garment ranking** counts claimed orders, not garment quantities.
- **Outstanding Balance** (right now, all orders): total price minus payments, only orders with a balance. It is not part of the period totals.
- **Periods:** Today, Last 7 Days, Last 30 Days (all ending on the Asia/Manila business date; `DEMO_DATE` still applies in demo mode) and Custom (From/To, both days included). Checks: real dates, start not after end, end not in the future, at most 92 days. Invalid input shows a message and falls back to Last 7 Days; the CSV answers 400.
- The Payments table shows the newest 50 of the period; the CSV has all.
- Dropped from the original because they no longer apply: "payment method not recorded", "unknown balance" and the data-limitations note (the database now requires a method, a price and a claim date).

## 3. CSV export (`/reports/export.csv`)

Same period parameters and the same `build_report()` as the page, so they always agree. Python `csv` module; UTF-8 with BOM and CRLF rows for Excel; ISO dates; money with 2 decimals; sections with readable headings (money received, production, claimed per day, by garment, payments, claimed orders, outstanding). Empty sections say "No … in this period". File name: `tahian-report-last-7-days-2026-10-22-to-2026-10-28.csv` (or `custom`). `safe_cell()` puts an apostrophe in front of customer/garment text that starts with `=`, `+`, `-`, `@`, tab or CR. Owner only (403 otherwise). No XLSX/PDF.

## 4. Global search (`/search.json`, header box)

- Types, waits 200 ms, asks the server; needs 2+ characters; results grouped with headings ("showing 4 of 9"); empty-state message; Escape and clicking outside close it; ArrowUp/Down + Enter work. Result text is shown with `x-text` (never as HTML).
- **Owner:** Customers (name, C-0001 id, mobile) → profile; Orders (number, customer, garment) → Order Details; Materials (name, description, location) → Inventory filtered; Tailors → Manage Tailors filtered.
- **Staff:** the same without Tailors. **Tailor:** only their own unfinished orders (→ My Work); nothing about other tailors, customers, stock or money. No price, payment or balance is ever returned. Parameterised SQL; `%` and `_` typed by users are escaped.
- Ctrl+K / Cmd+K: the original interface had no shortcut, so none was added.

## 5. Files added, modified, removed — see `docs/CHANGES.md`.

## 6. Database migration: none. Do not run any SQL for Phase 3.

## 7. Tests actually executed (build environment)

| What | Result |
|---|---|
| `python -m pytest` (real PostgreSQL 16, Flask test client) | **137 passed** (Phase 2 had 108; Phase 3 adds 29 net: 10 Reports/CSV and 9 search tests, plus new or rewritten inventory, assignment, Kanban and order-row tests) |
| `scripts/check_css_classes.py` | 0 missing classes (compiled CSS not rebuilt; no new classes) |
| `database/verify.sql` after all tests | 29 of 29 PASS |
| `python -m compileall`, template existence check | OK |
| Headless Chromium, desktop 1440 px and phone 390 px | 38 checks passed: Kanban instant search (+tailor filter, counts, clear), drag-and-drop, unpaid warning → payment window with 1,300.00, Staff reassign, clickable rows and ORD link, search (groups, Escape, outside click, arrows+Enter, empty state, material link, tailor view), adjust reasons by direction, new item first, Reports (owner page, invalid custom range, valid range, CSV download name, Staff 403, no sideways scroll on phone). No JavaScript errors (the one logged 403 was the deliberate Staff → Reports check). |

**Not executed here / needs your PC:** the real `psycopg` driver on Python 3.14 (the build used a libpq stand-in with the same SQL), real Chrome/Edge/Safari and a real phone, printing the job slip, opening the CSV in your Excel, HTTPS. The manual checklist is `docs/MANUAL-CHECKLIST.md`.
Tests that create orders run against whatever is in `tahian_db`, then delete only what they created. Reports tests use dates in early 2026 so your existing test records do not change the expected numbers. Run pytest only on a practice database.

## 8. Setup and testing (Windows PowerShell, project folder)

```
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/check_setup.py
python -m pytest
python app.py
```
Open http://127.0.0.1:5000. No SQL to run. Keep your `.env`.

## 9. Known limitations and remaining requirements

- Still not built (approved for later): automated SMS, QR generation and QR completion, offline sync, material allocation/deduction, Excel export.
- Kanban search sees the cards on the page (Claimed: newest 40). Header search covers everything.
- Reports: custom range max 92 days; the screen lists 50 payments; money is by recorded payment date, so a payment recorded later with an older date would change past reports.
- Report card order follows the original reports page, which differs from the order in your prompt list.

## 10. Source line counts (student-authored; excluding generated CSS, vendor libraries, caches)

| | Phase 2 | Phase 3 | Change |
|---|---|---|---|
| Python (app, no tests) | 2,234 | 2,463 | +229 |
| HTML templates | 2,381 | 2,659 | +278 |
| `static/app.js` | 118 | 159 | +41 |
| SQL (database/) | 532 | 532 | 0 |
| Tests | 1,109 | 1,531 | +422 |
| **Total** | **6,374** | **7,344** | **+970** (+548 without tests) |

## 11. Avoidable complexity for the cleanup phase

- The list-search code is repeated in four places (Customers, Orders, Kanban earlier, Tailors); a shared helper in `rules.py` could replace it.
- The big inline `<script>` blocks (`board()`, `inventoryPage()`, `orderForm()`) could move into `app.js` with comments.
- `views/orders.py` mixes list, create, details, payments, stage, assign, Rush and slip; it could be split.
- The three modal windows in `inventory.html` and the two in Order Details repeat the same markup (a shared macro).
- `export()` in `reports.py` is long; the CSV sections could be small helper functions.
- Test helpers (`make_customer`, `make_order`, `paid_order`) live in several test files; they could move to `conftest.py`.
- The measurement-version logic (`measurements.py`) and `change_stage()` are the hardest parts to explain; worth rehearsing for the defense.
