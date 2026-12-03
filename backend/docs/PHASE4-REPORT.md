# TahiAN Phase 4 report

Baseline: the clean Phase 3 project you uploaded (checked: identical to the build I had tested; 137 tests passed before any change).
Workflow unchanged: In Progress → Ready for Pickup → Claimed. Colours, fonts, logo and layout unchanged (0 CSS classes missing; `tahian.css` untouched).

## 1. The four Phase 3 corrections: all done and tested

| # | Correction | How |
|---|---|---|
| 2.1 | **Most urgent** sort | `MOST_URGENT_SQL` in `views/orders.py`: open Rush orders by earliest due date → other open orders by earliest due date → Claimed by most recent claim date. Ties: lower order number first (open) / higher first (claimed), so the order never shuffles. Kanban sorting untouched. |
| 2.2 | **Rush only** filter | Toggle link next to the stage tabs (uses `is_rush`, no new column). Combines with search, stage, payment, due date, tailor and sort; kept by tabs, selects and pagination; pressing it again returns to all orders; the tab counts and "Showing x of y" follow it. |
| 2.3 | Sort labels | **Newest first** (default, by order number = creation order) / **Most urgent** / **Due date: latest first**. Old "Due date: most urgent" was the same idea as Most urgent and is removed (no duplicates). No extra options added. |
| 2.4 | **Ctrl+K / Cmd+K** | Cause: Phase 3 never had a handler (the original design only drew the hint). Added one `shortcut()` in `globalSearch()` (`app.js`), attached once in `_header.html`; it focuses and selects the search box and calls `preventDefault()`. Escape still closes the results. Same box and authorization for every role. Tested in headless Chromium on 4 pages and 3 roles. |

## 2. SMS trigger and workflow

Only `production.change_stage()` on a committed **first** In Progress → Ready move (Tailor workspace, Kanban, Order Details all use it): the pending SMS row is written in the same transaction, the SMS is sent **after the commit**. Page views, refresh, payments, assignment, edits, Rush, claim, app start and installing Phase 4 send nothing. Existing Ready orders are never texted. Details: `docs/SMS.md`.

## 3. Provider

**Semaphore** (documented API read at https://api.semaphore.co/docs): `POST /api/v4/messages` with `apikey`, `number`, `message`, optional `sendername`. The SRS names no provider, so this is **our choice and needs approval**. Not documented by Semaphore, so not assumed: error codes/bodies, number-format rule (we send `09XXXXXXXXX`, as in its examples), idempotency, handset delivery reports. Nothing was run against Semaphore.

## 4. Simulation and live

`SMS_MODE=simulation` is the default (message built and recorded as *simulated*, nothing sent). Live: `SMS_MODE=live` + `SEMAPHORE_API_KEY` (+ optional `SMS_ALLOWED_RECIPIENTS`, `SEMAPHORE_SENDER_NAME`, `SMS_SHOP_NAME`, `SMS_TIMEOUT_SECONDS`). `.env.example` has empty placeholders. One-real-message procedure: `docs/SMS.md` §8 (`scripts/send_test_sms.py`). Never use live mode with the demo customers.

## 5. Statuses, retry, duplicates

pending / simulated / accepted / failed / unknown (+ `delivered` reserved, never set: Semaphore documents no handset report, so "accepted" is shown as "SMS accepted by provider"). One automatic text per order, ever (a back-and-forward correction does not resend). Retry: automatic only for safe failures (never reached the provider, HTTP 429), max 3 attempts, by `scripts/retry_sms.py`; uncertain (timeouts, 5xx, unreadable answer) and permanent errors are never retried automatically; manual *Retry SMS* (Owner/Staff, 403 for Tailors) for failed/unknown. **Not claimed:** exactly-once delivery (a crash after the provider accepted and before we saved the result shows as *unknown*).

## 6. Database change: migration 003

Reused `notification_logs`; added `message_text`, `retryable`, and made `recipient` nullable. **Existing database:** pgAdmin → `database/migrations/003_pickup_sms.sql` (once) → `003_verify.sql` (10 PASS) → `database/verify.sql` (29 PASS). **Fresh install:** `schema.sql` already contains it. Verified here: a Phase 3 database + 003 and a fresh install have identical `notification_logs` columns and constraints; no rows added or changed; safe to run twice.

## 7. Material deduction: **not implemented — pending confirmation**

The documents give no rules (which materials, quantities/units, when deducted, reassignment, corrections). `docs/MATERIALS.md` lists the 7 questions the client must answer and what exists (`inventory_items`, `stock_logs`, unused `order_materials`). Assigning a tailor does not change stock. Inventory untouched.

## 8. Offline sync: **partly implemented (minimal), approval needed for more**

Tailor's "Mark Ready for Pickup" is queued in the browser while offline ("Waiting to sync. Not saved yet."), sent when back online, refused cleanly if stale/denied, and never duplicated (existing `request_id`). Only order id, request id and expected stage are stored. Not done (needs approval): offline page loading/service worker, other offline actions, background sync. `docs/OFFLINE.md`.

## 9. Files

Added: `sms.py`, `database/migrations/003_pickup_sms.sql`, `003_verify.sql`, `scripts/retry_sms.py`, `scripts/send_test_sms.py`, `tests/test_sms.py`, `tests/test_offline.py`, `docs/SMS.md`, `OFFLINE.md`, `MATERIALS.md`, `PHASE4-REPORT.md`.
Modified: `production.py`, `views/orders.py`, `templates/orders.html`, `order_detail.html`, `tailor_work.html`, `_header.html`, `static/app.js`, `config.py`, `.env.example`, `database/schema.sql`, `scripts/check_setup.py`, `tests/test_orders.py`, `tests/test_search.py`, README and the other docs. Removed: nothing. Full list: `docs/CHANGES.md`.
Reports/payments/`DEMO_DATE`: untouched (Reports tests pass; figures reconcile as before). To disable the demo date for finalization, leave `DEMO_DATE=` empty in `.env` (README step 4); no stored date is changed.

## 10. Tests

| Kind | What | Result |
|---|---|---|
| **Executed**: pytest, Flask client, real PostgreSQL 16 (psycopg replaced by a libpq stand-in) | all tests | **194 passed** (137 old + 57 new: Orders sort/filter/labels 5, search shortcut wiring 2, offline server rules 4, SMS 46) |
| Simulation tests | `tests/test_sms.py` (24): trigger rules, message text paid/partial, no provider call, duplicates, corrections, concurrency, missing number, historical orders, Tailor denied | passed |
| Substitute-driver / mocked HTTP | `tests/test_sms.py` (22): request format, accepted vs delivered, 12 provider outcomes, bounded and manual retry, key not leaked | passed — **proves our code, not Semaphore** |
| Real-PostgreSQL checks | migration 003 on a Phase 3 DB, fresh install, `verify.sql` 29 PASS, `003_verify.sql` 10 PASS, CSS check 0 missing, compile check | passed |
| Browser (headless Chromium, run by me) | Ctrl+K and Cmd+K ×4 pages/3 roles, Escape, Rush toggle with other filters (390/820/1280 px), offline queue (offline → banner → reconnect → saved), SMS block, no JS errors | all passed |
| **NOT done: needs real credentials** | a real SMS to a phone; Semaphore's real number format and error behaviour; real `psycopg` on Python 3.14/Windows; real Chrome/Edge/Safari and a phone | **you must check** (`docs/MANUAL-CHECKLIST.md`, `docs/SMS.md` §8) |

## 11. Install and verify (Windows PowerShell, project folder)

1. Back up `tahian_db` (optional). pgAdmin: run `003_pickup_sms.sql`, then `003_verify.sql` (10 PASS) and `verify.sql` (29 PASS).
2. Replace the project files (keep `.env`). Add the SMS lines from `.env.example` to `.env` (keep `SMS_MODE=simulation`).
3. `python scripts/check_setup.py` → "Pickup SMS columns - OK". `python scripts/check_css_classes.py` → 0 missing. `python -m pytest` → 194 passed.
4. `python app.py`; follow the "Phase 4 additions" in `docs/MANUAL-CHECKLIST.md`.

## 12. Left for Phase 5 / decisions

QR (job slip placeholder; will use `change_stage()`), navigation blinking, frontend polish; real SMS test and provider approval; client answers on materials; decision on full offline mode; customer SMS consent; HTTPS hosting; update outdated SRS diagrams.

## 13. Lines of code (same method as Phase 3: all non-test `.py` incl. scripts, templates, `app.js`, all `.sql`; generated CSS, libraries, venv, caches, docs and tests excluded)

| | Phase 3 | Phase 4 | Change |
|---|---|---|---|
| Python app | 2,463 | 2,822 | +359 (`sms.py` 239, orders 42, scripts 52, production 7, config 11, check_setup 8) |
| HTML templates | 2,659 | 2,757 | +98 (tailor_work 68, order_detail 21, orders 9) |
| `app.js` | 159 | 166 | +7 |
| SQL | 532 | 585 | +53 (two new migration files 51, schema 2) |
| **Total without tests** | **5,813** | **6,330** | **+517** |
| Tests (reported separately) | 1,531 | 2,169 | +638 (test_sms 458, test_offline 65, orders 96, search 19) |
| Grand total with tests (the Phase 3 report's 7,344 method) | 7,344 | 8,499 | +1,155 |

## 14. Avoidable complexity (candidates for Phase 6 cleanup)

- The retry design (`retryable` column, `retry_sms.py`, stale-pending handling in `effective_status`/`add_attempt`) is the most intricate part. If the group accepts "manual Retry button only", the column, script and ~40 lines can go.
- 12 provider outcomes in `send_with_semaphore`: could shrink to accepted / failed / unknown once real Semaphore behaviour is known.
- `scripts/send_test_sms.py` can be deleted after the one real test.
- The offline queue (~65 lines in `tailor_work.html`) and the JSON branch in `orders.move` exist only for FR-12; drop both if the client does not want it.
- `test_sms.py` is long because every provider outcome is a case; could be trimmed after the provider is confirmed.
- Pre-existing: `views/orders.py` `index()` is long (filters + sort + counts); Phase 6 could split it.
