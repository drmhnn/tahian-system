# TahiAN project guide (for the code defense)

## How one page request works
1. The browser asks for a URL, for example `/`.
2. Flask (`app.py`) runs two functions **before** the page function:
   `load_logged_in_user()` (who is signed in?) and `check_csrf()` (is a POST form genuine?).
3. The page function (for example `dashboard.index` in `views/dashboard.py`) runs SQL queries with `query_all` / `query_one`
   from `db.py`, then calls `render_template(...)` with the results.
4. The Jinja template (`templates/dashboard.html`) turns the results into HTML. It extends `layout.html`, so the sidebar and header
   are written only once.
5. At the end of the request `close_db()` closes the database connection.

## Files

| File | Purpose |
|---|---|
| `app.py` | Creates the Flask app: settings, before/after-request functions, error pages, registers the pages. |
| `config.py` | Reads settings (SECRET_KEY, DATABASE_URL ...) from environment variables / `.env`. |
| `db.py` | `get_db()` opens one connection per request. `query_all`, `query_one`, `execute`, `commit`. |
| `security.py` | Login check, role check, CSRF token. Decorators `@login_required` and `@roles_required("owner")`. |
| `helpers.py` | Manila business date, peso format, due-date state, the sidebar link list. |
| `views/auth.py` | `/login` and `/logout`. |
| `views/dashboard.py` | Dashboard figures from SQL. |
| `views/customers.py` | Customer list, profile, edit, measurement history, search. |
| `views/orders.py` | Orders list, create order, details, payments, assign tailor, Rush, job slip, and the stage endpoint. |
| `sms.py` | Pickup SMS. `queue_pickup_sms()` (inside the stage-change transaction), `send_notification()` (after the commit), `send_with_semaphore()`, `retry_notification()`, `retry_safe_failures()`. Explained in `docs/SMS.md`. |
| `views/kanban.py` | The three-column board and its sort rules. |
| `views/tailor_work.py` | The tailor's own orders and the Mark Ready button. |
| `views/tailors.py` | Manage Tailors (Owner only). |
| `views/inventory.py` | Materials, restock, adjust, stock history. |
| `views/reports.py` | Reports page and CSV export (Owner only). `build_report()` is the one function behind both. |
| `views/search.py` | `/search.json` for the header search box; results depend on the role. |
| `icons.py` | The Lucide icon drawings as ready-made SVG text. `fill_icons(html)` puts them into `<i data-lucide="...">` before a page is sent, so icons are there at the first paint. |
| `rules.py` | Every form check (names, phone, money, measurements, stock quantities) in one place. |
| `measurements.py` | Versioned measurements: `save_new_version`, `find_current`, `same_values`, `history_for_customer`. |
| `payments.py` | `get_balance` and `add_payment`. |
| `production.py` | The three stages and the ONE function that changes a stage: `change_stage()`. |
| `templates/` | `base.html` (head), `layout.html` (shell), `_sidebar.html`, `_header.html`, `_macros.html`, one file per page. |
| `static/` | `tahian.css` (generated Tailwind), `app.js` (small helpers, row click, icon fallback), fonts, logo, Alpine, Lucide. |
| `tailwind/` | Source for the generated stylesheet (`styles.css`, `theme.js`). Authored, not generated. |
| `database/` | Your verified `schema.sql`, `seed.sql`, `verify.sql`, plus optional migrations. |
| `scripts/` | `create_user.py`, `reset_password.py`, `check_setup.py`, `check_css_classes.py`. |
| `tests/` | pytest tests. |

## Key ideas to explain

- **Password hashing.** Passwords are never stored. `generate_password_hash` makes a salted PBKDF2 hash; `check_password_hash`
  compares a typed password with the stored hash (`views/auth.py`). The seeded demo hashes work with the same function.
- **Sessions.** After login the server stores only `user_id` in a signed cookie. Every request re-reads the user from the database
  (`load_logged_in_user`), so a deactivated account is locked out at once.
- **Role permissions are checked on the server.** Hiding a sidebar link is only cosmetic. `@roles_required("owner")` on the page
  function is what actually blocks access (403).
- **CSRF.** Each form includes `<input type="hidden" name="csrf_token">`. The server rejects a POST whose token does not match the session.
- **Parameterized SQL.** Values are passed separately (`WHERE username = %s`, `(username,)`), never pasted into the SQL text.
- **Balances.** Balance = `total_price` minus the sum of payment rows. No balance column exists to get out of date.
- **Transactions.** psycopg starts a transaction on the first query; `commit()` saves it; closing without commit undoes it.

## The Phase 2 ideas to explain

- **Three stages, one function.** `STAGES = ["in_progress", "ready", "claimed"]` (`production.py`). Kanban buttons, drag-and-drop, Order Details and the
  Tailor workspace all POST to `/orders/<id>/stage`, which calls `change_stage()`. Because there is only one place, the rules cannot differ between screens,
  and the future QR scan will use the same function.
- **What `change_stage()` does, in order:** lock the order row (`SELECT ... FOR UPDATE`) → ignore a repeat of the same `request_id` →
  refuse if the order is no longer in the stage the page showed (`expected_stage`, protects against two people clicking) → allow only one step
  forward or back → check the person's permission (`user_may_move`) → if claiming with a balance, ask for confirmation → set or clear `claimed_date` →
  write the history row → (only for the first In Progress → Ready of an order) write the pending SMS record, same transaction → commit →
  send the SMS (`sms.send_notification`). The send happens after the commit and can never undo the move.
- **Pickup SMS (`sms.py`).** `queue_pickup_sms` writes one `pending` row to `notification_logs` inside the stage-change transaction (nothing if the order was
  already notified); `send_notification` sends it after the commit: simulation by default, or one POST to Semaphore with the standard library (`urllib`).
  `send_with_semaphore` sorts the outcome into accepted / failed (safe to retry or not) / unknown. `retry_notification` is the Retry button,
  `retry_safe_failures` is `scripts/retry_sms.py`. See `docs/SMS.md`.
- **Orders list sorting.** `SORT_SQL` in `views/orders.py` holds the three sorts; `MOST_URGENT_SQL` is one ORDER BY with CASE groups (open Rush → other open → Claimed).
  "Rush only" is one more `WHERE is_rush` condition, like the other filters.
- **Ctrl+K.** `shortcut()` in `globalSearch()` (`static/app.js`), attached once in `templates/_header.html` with `@keydown.window`.
- **Offline queue.** `tailorQueue()` at the bottom of `templates/tailor_work.html`; it sends to the same `/orders/<id>/stage` and asks for JSON (see `docs/OFFLINE.md`).
- **Permissions by role (`user_may_move`).** Tailor: own order, In Progress → Ready only. Staff: any one step except undoing a claim. Owner: any one step.
- **Measurement versions.** `save_new_version` locks the customer, marks the old record not current, inserts a new one. An order stores `measurement_id`,
  so old orders keep the exact numbers they were made with.
- **Balance** is never stored: `get_balance` = total minus the sum of payments, calculated after locking the order. This also blocks overpayment.
- **Inventory.** `write_change` updates the quantity and inserts the stock log row in the same transaction. `stock_status` gives out / low / in.
  Database CHECK rules also refuse negative stock and fractional pieces, so the rules hold even if the code is wrong.
- **Legacy history.** Old Cutting/Sewing/Fitting rows were converted to In Progress; the original word is kept in `legacy_*` audit columns that the app never reads as a stage.
- **Pages with pop-ups** use Alpine.js (`x-data`) and send forms with `postForm()` in `static/app.js`; the server replies with JSON (`ok`, `errors`) and ALWAYS re-checks everything.
- **Tests** (`tests/`) use the Flask test client against a real PostgreSQL database and delete the rows they create (`clean_db` fixture).

## Phase 3 ideas to explain

- **Reports use the payments table.** Cash = SUM of payments with method Cash and a payment date inside the period; GCash likewise; Total = Cash + GCash.
  An order paid in three payments is three rows, each counted once, on its own date. Claimed Orders are counted by `claimed_date`, not by payment or order date.
- **One function, two outputs.** `build_report(start, end)` feeds both the page and the CSV, so they can never disagree.
- **Period checks** (`read_period`): the dates must be real, start not after end, end not in the future, at most 92 days. Otherwise a message is shown (the CSV answers 400).
- **CSV safety.** The `csv` module quotes commas and quotes. `safe_cell()` puts an apostrophe before text starting with `= + - @` so Excel cannot run it as a formula.
- **Search is server-side.** `globalSearch()` in `app.js` waits 200 ms after typing, asks `/search.json?q=...`, and shows the answer with `x-text` (plain text). The server decides what each role may see.
- **Kanban search is client-side.** All cards are already on the page, so the browser just hides the ones that do not match (`matches()` in `kanban.html`).
- **Adjustment reasons** depend on direction: the server compares the new quantity with the current one and accepts only the reasons in `ADJUST_REASONS["increase" or "decrease"]`.


## Phase 5 ideas to explain

- **The QR is only an address.** `helpers.qr_svg(text)` asks the `segno` package for the picture. The slip passes `APP_BASE_URL + "/o/<order id>"`; nothing else goes in.
- **Scanning never changes data.** `GET /o/<id>` (`orders.scan`) only redirects: Tailor → `/my-work/<id>` (`tailor_work.one_order`, 403 unless the order is assigned to that tailor and not Claimed), Owner/Staff → Order Details.
  The change happens only when the person presses the button: a POST with CSRF to the existing `/orders/<id>/stage`, which calls the same `change_stage()` as every other screen.
- **Why `APP_BASE_URL` and not the request's Host header:** the Host header comes from the sender, so it could be forged. The setting comes from `.env`.
- **Return after sign in:** `safe_next_url()` accepts only local paths, so `?next=/o/1042` works and `?next=https://evil.example` is ignored.
- **Row click:** one handler in `app.js` for every `<tr data-href="...">` (Dashboard and Orders). It ignores clicks on links, buttons and form controls.
- **Why pages flashed:** icons were empty boxes until `app.js` ran after the first paint, and fonts swapped in late. Now `after_request` calls `icons.fill_icons()` (icons already inside the HTML) and the fonts use `font-display: block` (they are preloaded). Details in `docs/PHASE5-REPORT.md`.
