# Project guide (for the technical defense)

## How one page request works

1. The browser asks for a URL, for example `/`.
2. Flask (`app.py`) runs two functions before the page function: `load_logged_in_user()` (who is signed in?) and `check_csrf()` (is a POST genuine?).
3. The page function (for example `dashboard.index` in `views/dashboard.py`) runs SQL with `query_all` / `query_one` from `db.py` and calls `render_template(...)`.
4. The Jinja template extends `layout.html`, so the sidebar and header are written once. `after_request` fills the icon drawings into the HTML (`icons.py`).
5. At the end of the request `close_db()` closes the connection.

## Files

| File | Purpose |
|---|---|
| `app.py`, `config.py` | Creates the Flask app; reads settings from environment variables and `.env`. |
| `db.py` | One connection per request: `get_db`, `query_all`, `query_one`, `execute`, `commit`, `rollback`. |
| `security.py` | Login check, role check, CSRF token, safe redirect (`safe_next_url`). Decorator `@roles_required(...)` on every page. |
| `helpers.py` | Manila business date, peso format, due-date state, sidebar links, `qr_svg()`. |
| `icons.py` | Lucide icon drawings as SVG text; `fill_icons()` puts them into every page so icons are there at the first paint. |
| `rules.py` | Every form check (names, phone, money, measurements, stock quantities) in one place. |
| `measurements.py`, `payments.py` | Versioned measurements; balance and payments. |
| `production.py` | The three stages and the one function that changes a stage: `change_stage()`. |
| `sms.py` | Pickup SMS: message, simulation, Semaphore call, statuses, retry. |
| `views/` | One file per area: auth, dashboard, customers, orders (list, create, details, payments, assignment, job slip, QR scan), kanban, tailor_work, tailors, inventory, reports, search. |
| `templates/` | `base.html`, `layout.html`, `_sidebar.html`, `_header.html`, one file per page, and shared pieces: `_macros.html` (page title, card title, pop-up, form field, select, badges, empty state), `_customer_modal.html` (Add Customer and Edit Details), `_garment_picker.html`, `_measure_inputs.html`. |
| `static/` | `tahian.css` (generated), `app.js` (row click, `sendForm`, `measurementForm`, header search), fonts, logo, HTMX, Alpine.js and the license notices. |
| `tailwind/` | Source for the stylesheet (`styles.css`, `theme.js`). |
| `database/` | `schema.sql`, `seed.sql`, `verify.sql`, migrations. |
| `scripts/` | Accounts and checks: `create_user.py`, `reset_password.py`, `check_setup.py`, `check_css_classes.py`. SMS: `retry_sms.py`, `send_test_sms.py`. Databases: `dbtools.py` (picks a database by name, prints it without the password), `init_database.py` (new empty `tahian_demo_db` or `tahian_production_db` with the complete schema), `create_demo_accounts.py` and `demo_people.py` (demonstration accounts), `seed_demo.py` (the fictional records and its 60 checks). Phone testing: `run_lan.py` (starts the app for the local network with the debugger off). |
| `tests/` | pytest tests. |

## Ideas to explain

- **Password hashing.** Passwords are stored only as salted hashes (`generate_password_hash`, `check_password_hash` in `views/auth.py`).
- **Sessions.** The signed cookie holds only `user_id`; every request re-reads the user, so a deactivated account loses access at once.
- **Permissions are checked on the server.** `@roles_required("owner")` blocks the page (403); hiding a link is only cosmetic. A Tailor can reach only orders assigned to them.
- **CSRF.** Each form carries a token that must match the session. JSON requests send it in the `X-CSRF-Token` header.
- **Parameterized SQL.** Values travel separately (`WHERE username = %s`), never pasted into the SQL text.
- **Balance** is total price minus the sum of payments, calculated after locking the order, so no stored balance can go out of date and overpayment is refused.
- **Transactions.** psycopg starts one on the first query; `commit()` saves; closing without commit undoes. Order creation, stage changes, payments and stock changes each use one transaction.
- **One stage-change function.** Kanban buttons, drag-and-drop, Order Details, the Tailor workspace and the QR page all post to `/orders/<id>/stage`, which calls `change_stage()`.
  It locks the order row, ignores a repeated `request_id`, refuses a stale `expected_stage`, allows one step only, checks the role (`user_may_move`),
  asks for confirmation when claiming with a balance, writes the history row, writes the pending SMS record in the same transaction, commits, then sends the SMS.
- **Pickup SMS.** `queue_pickup_sms` (inside the transaction) and `send_notification` (after the commit) mean a sending problem never undoes the move. One automatic text per order.
- **QR code.** `qr_svg()` draws the code with segno from `APP_BASE_URL + /o/<order id>`. `GET /o/<id>` (`orders.scan`) only redirects: Tailors to `/my-work/<id>`
  (403 unless assigned and not Claimed), Owner and Staff to Order Details. Nothing changes until the POST from the Mark Ready button. The base URL comes from the settings,
  never from the Host header. `safe_next_url` lets the sign-in page return to `/o/<id>` but not to another website.
- **Measurement versions.** `save_new_version` locks the customer, clears `is_current` on the old record and inserts a new one. An order stores `measurement_id`, so old orders keep their numbers.
- **Inventory.** `write_change` updates the quantity and inserts the stock log in the same transaction; database CHECK rules refuse negative stock and fractional pieces.
- **Reports.** `build_report(start, end)` feeds both the page and the CSV. Cash and GCash come from payment rows by payment date; claimed orders by claim date. `safe_cell()` stops spreadsheet formulas in the CSV.
- **Orders list.** `SORT_SQL` in `views/orders.py` holds the sorts; "Rush only" is one more `WHERE` condition.
- **Deadline-first sorting (proposed rule, awaiting client confirmation).** `DEADLINE_SORT` in `views/dashboard.py` is the single rule for open orders: earliest due date, then Rush, then older `order_date`, then `order_id`; no due date goes last. Orders (Most urgent), both open Kanban columns, My Work (In Progress first, then Ready) and the Dashboard pickup list all use it. Claimed orders are sorted by latest claim.
- **Live search.** On Orders, Customers and Inventory `search_box(..., live=url)` adds `hx-get` to the search input: after 300 ms without typing, HTMX sends the form's values (all filters) and swaps only `#results` (the table and its footer); the tab links in `#tabs` / `#low` are swapped too because they carry the search text. `hx-sync="closest form:replace"` cancels an older request, so a slow old answer cannot overwrite a newer one, and the input itself is never replaced. `hx-replace-url` keeps the address bar in step. Pressing Enter still submits the normal form. The page number is not in the form, so every new search starts at page 1.
- **"New" badge.** `ORDER_ROWS_SQL` (views/dashboard.py) computes `is_new`: the order's first `order_stage_logs` row (written in the same transaction as the order) is less than 24 hours old (database clock, not `DEMO_DATE`) and the order is not Claimed. `orders` has no creation-time column, so this row is the creation timestamp; editing, assigning or paying never changes it.
- **Pop-ups.** `modal(..., entry=true)` marks data-entry pop-ups: a click on the dark background never closes them, and Escape, X and Cancel ask first once something was typed (`mayClose()` in `app.js`). Other dialogs close at once. Escape is handled once, inside the `modal` macro.
- **Pop-ups and forms** use Alpine.js (`x-data`) and send forms with one function, `sendForm()` in `app.js`. The server answers with JSON:
  422 with a message per field, 409 with possible duplicate customers, or `{ok: true, redirect: ...}`. The server always re-checks everything.
- **Template macros.** Repeated markup lives once in `_macros.html` (for example `field()`, `select()`, `modal()`, `stage_badge()`), so a change to a form field or a badge is made in one place.
- **Clickable rows.** One handler in `app.js` for every `<tr data-href>` (Dashboard, Orders, Customers, Customer Profile); links and buttons inside a row keep their own action.
- **Kanban moves.** A drop or button fills the card's hidden stage form and submits it (`send()` in `kanban.html`). HTMX posts it to `/orders/<id>/stage` (`hx-sync="this:drop"` allows one move at a time); the server answers with a redirect back to the board, and only the page content is swapped. A refusal (stale, denied) is shown in red above the board. The JSON answer of `orders.move` is kept only for the My Work offline queue.
- **Offline queue.** `tailorQueue()` in `templates/tailor_work.html` queues the Mark Ready tap in `localStorage` when offline (or signed out) and replays it, oldest first, to the same endpoint, which answers JSON (`ok`, `duplicate` or a refusal). The server repeats every check; the `request_id` prevents double counting.
- **Database set-up.** `init_database.py` creates a database by name and applies `schema.sql` once (the schema already contains migrations 002 and 003, so a new database needs none). `seed_demo.py` builds the whole dataset in memory from a fixed seed (`build()`), inserts it in one transaction and then runs `check()`; it never deducts materials and uses only `0900` numbers. `sms.py` refuses `0900` numbers in live mode as a second safety net.
- **Choosing the settings file.** `TAHIAN_ENV_FILE` (read in `config.py`) selects `.env.demo` or `.env.production` for one PowerShell window without editing `.env`.
- **Tests** use the Flask test client on a real PostgreSQL database and delete the rows they create (`clean_db` fixture).

## Open decisions and limitations

These need the client's or adviser's decision; none has been guessed in the code.

1. **Material allocation and deduction (SRS FR-13).** Not implemented. Stock changes only by hand (Add, Restock, Adjust, "Material Used"). The documents do not give the rules. Questions for the client:
   which materials an order uses (per order or per garment type; fabric only, or thread, buttons, zippers too); how much per garment (a table or typed per order, units and decimals);
   whether customer-supplied fabric or bulk school orders deduct anything; when the deduction happens (at assignment as the SRS says, at Ready, or on confirmation);
   what happens when stock is insufficient (block, warn, or allow negative); whether reassignment, quantity edits or corrections return stock; who may enter or change quantities.
   The table `order_materials` is only a foundation. Purchasing, suppliers and material planning are out of scope.
2. **Offline updates (FR-12 / NFR-05).** Partly implemented (see `docs/USER-GUIDE.md`). The client or adviser must decide whether this is enough or whether an installable offline
   application with cached pages is required.
3. **SMS provider.** Semaphore is the group's choice, because the SRS names no provider; the adviser or client should approve it. The module is small enough to replace.
   The request format follows Semaphore's published documentation, which gives no error codes or sample responses; the one-message test confirms the number format. Customer consent for SMS is a client matter.
4. **Real-device checks** not yet done: physical smartphone QR scanning, paper printing, live SMS delivery, real offline behaviour on a phone, and the whole suite with the real `psycopg` on Windows (`docs/TESTING.md`, "Results of the final preparation round").
5. **Navigation (HTMX).** `layout.html` puts `hx-boost` on the shell, so links and ordinary forms are fetched by HTMX. `hx-select="#page"` keeps only the page content from the answer and `hx-select-oob="#nav"` also updates the sidebar highlight; the sidebar and header are never replaced. `hx-history="false"` stores no page copies: Back and Forward ask the server again, so nothing confidential stays in the browser after logout. A signed-out HTMX request gets `204` with `HX-Redirect` (`security.to_login`), so the whole window goes to the sign-in page. `visit(url)` in `app.js` is the same navigation started from JavaScript. Rules: login, logout, the CSV and `target="_blank"` links are ordinary navigation; a form handled by Alpine (`@submit.prevent`) needs `hx-boost="false"`. The htmx setting `attributesToSettle: []` (in `base.html`) stops htmx from copying old `style` attributes over Alpine's `x-show`. The server still returns the full page: this is a partial update of the screen, not a smaller response.
6. **Deployment.** HTTPS hosting, a fixed public `APP_BASE_URL`, backups and the limited database login are still to be arranged (`docs/USER-GUIDE.md`, "Preparing for real use").
7. **Design documents.** The Use Case Diagram's generalization arrows would give Tailors Staff functions; the code follows the written requirements instead.
   The Class Diagram and ERD do not show `order_stage_logs`, `is_rush`, `payment_kind`, `notification_logs` or the legacy audit columns, and the SRS lists the old Cutting, Sewing and Fitting stages. These documents need updating.
8. **Choices made by the group** that the adviser may review: three stages replace Cutting, Sewing and Fitting; a customer's type is locked once they have orders; the Kanban Claimed column shows the 40 most recent claims;
   a Tailor can only be linked to a login through Manage Tailors; the demonstration "Notify" button was replaced by the real automatic SMS.
