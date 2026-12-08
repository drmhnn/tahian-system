# Testing

## Automated tests (pytest)

The tests use the Flask test client against a real PostgreSQL database. They create orders, customers, payments and other rows and delete them afterwards,
and they expect the demonstration data from `database/seed.sql`. **Never run them against a database that holds real or manually entered data.**
Use a separate test database:

1. In pgAdmin create an empty database named `tahian_test`.
2. Run `database/schema.sql`, `database/seed.sql` and `database/verify.sql` in it (29 PASS). `seed.sql` only accepts `tahian_db` and `tahian_test`.
3. In PowerShell, from the project folder (the one with `app.py`), with the virtual environment active, point the tests at the test database for this terminal only:
   ```
   $env:DATABASE_URL = "postgresql://postgres:YOUR_PASSWORD@localhost:5432/tahian_test"
   python -m pytest
   ```
   (Do not put the test URL in `.env`.) A full run takes about one minute.
4. Afterwards `database/verify.sql` on `tahian_test` should still show 29 PASS and `database/migrations/003_verify.sql` 10 PASS.

A scratch database is also needed by `tests/test_database_setup.py`: it creates and drops its own database `tahian_pytest_setup` to test the demonstration and production set-up scripts,
so the PostgreSQL login in `DATABASE_URL` must be allowed to create databases (the `postgres` account is). If it is not, those tests are skipped and say why.
They never touch `tahian_db`, `tahian_demo_db` or `tahian_production_db`.

The tests cover: sign-in, lockout and CSRF; role permissions for every area; customers and measurement versions; order creation, quantity, Rush, deadlines and assignment;
Orders search (customer name and any part of the number shown on screen, such as `104` or `ord-104`); payments and balances; the three-stage workflow and its repeat and stale-request protection; Kanban ordering;
Tailor workspace restrictions; inventory, stock history and direction-specific adjustment reasons; Reports, period validation and CSV export; global search and the Ctrl+K wiring;
pickup SMS (simulation and mocked provider answers, duplicate prevention, retry rules, refusal of fictional `0900` numbers in live mode); the offline request rules; QR address, scan redirects, sign-in return and authorization;
the LAN launcher (no debugger); the database set-up scripts (empty production database, the schema containing what migrations 002 and 003 add, consistent and reproducible demonstration data, tailor-to-user links, hashed passwords,
no real numbers, `TAHIAN_ENV_FILE`); Dashboard and table links; server-drawn icons.
No test sends a real SMS, and no automated test checks a real phone camera or printer.

Other checks:

| Command | Purpose |
|---|---|
| `python scripts/check_css_classes.py` | Every Tailwind class used in a template exists in `static/tahian.css` (expect "0 class(es) not found"). |
| `python scripts/check_setup.py` | Read-only check of the connection, tables, migrations, record counts, tailor links, and demo accounts in a production-named database (an error). |
| `python scripts/seed_demo.py --check` | Re-runs the 60 integrity and coverage checks on `tahian_demo_db` (read-only). |
| `python -m compileall -q .` | Python syntax check. |

## Manual checklist (about 20 minutes, on your PC and phone)

Use `DEMO_DATE=2026-10-28` with the demonstration data. Tick each item.

**Setup**
- [ ] `python scripts/check_setup.py` reports no missing migration; `python app.py` starts and the login page opens.
- [ ] `python -m pytest` passes on your PC against `tahian_test` (this also proves the real psycopg driver works on your machine).

**Owner (`demo_owner`)**
- [ ] The Kanban shows exactly three columns. Drag a card from In Progress to Ready for Pickup; the sidebar and header do not reload and the card stays there after refresh. Change a tailor on a card; Unassigned works.
- [ ] Mark an unpaid order Claimed: a warning appears; after confirming, the order is Claimed and still shows its balance. "Record payment first" opens Order Details with the payment window open.
- [ ] Manage Tailors: add and deactivate a tailor; the tailor disappears from the assign list while old orders keep the name.
- [ ] Reports: Today, Last 7 Days, Last 30 Days and Custom work; wrong dates show a message; Export CSV opens in Excel with readable headings.
- [ ] Inventory: add a material (it appears first), restock, adjust (only increase reasons for a higher quantity, only decrease reasons for a lower one), open its history; low stock is amber and out of stock is red.

**Staff (`demo_staff`)**
- [ ] Customers: register a customer, update measurements (a new version appears, the old one stays). Clicking anywhere on a row opens the profile; the name link also works.
- [ ] Create Order for a bulk and an individual customer, with a custom garment. Staff can assign and reassign a tailor but cannot change Rush or open Reports or Manage Tailors (403).
- [ ] Orders: sort by Most urgent, Rush only filter, row click opens the order, Back to Orders returns to the list (also after opening the order by typing its address). Customer Profile has Back to Customers.
- [ ] Record a partial payment; the balance falls and an overpayment is refused.

**Tailor (`demo_tailor`)**
- [ ] Only the tailor's own orders appear; Customers, Inventory, Payments, Reports and other tailors' orders are refused (403). There is no claim button.
- [ ] Mark Ready for Pickup works on an In Progress order.
- [ ] Offline (phone, or Chrome DevTools, Network, Offline): tap Mark Ready for Pickup; the card says "Waiting to sync. Not saved yet." After going online it saves by itself, with one history row and one SMS record.
- [ ] Signed out while a tap is waiting: it stays queued, and is sent after signing in again and opening My Work.

**Pickup SMS (simulation)**
- [ ] An In Progress order shows "Preview · not sent" in Pickup Notice Preview. Marking it Ready makes that card show "SMS simulated" with the same text (nothing was sent). Moving it back and to Ready again adds no second record.

**QR job slip (needs your phone and a printer or screen; follow "Opening a job slip from a smartphone")**
- [ ] The job slip shows the logo, a QR code, order number, garment and quantity, tailor, measurements, instructions, deadline and Rush, and prints as one portrait page (Print preview).
- [ ] Follow "Job slip QR codes" in `docs/USER-GUIDE.md`: scan with the phone camera, sign in, the order opens and nothing changes yet; Mark Ready for Pickup makes the order Ready and creates one SMS record.
- [ ] Scanning the same slip again shows the order on the pickup shelf without a button; signed in as another tailor, access is refused.

**Appearance**
- [ ] Dashboard Recent Orders: names such as "Demo Customer A" stay on one line; badges, amounts and tailor names do not wrap; long names wrap between words.
- [ ] Customer Profile: Saved Measurements (wide, left) beside Measurement History (narrow, right), Order History below; on a phone they stack. Clicking an order row opens it.
- [ ] With `DEMO_DATE` set, the header shows "Demo data · October 28, 2026"; with it empty, no label and no setup instructions appear anywhere.
- [ ] The workspace background shows a faint linen texture; the header, cards, tables, forms and pop-ups stay solid. Table headings are dark grey on a pale grey bar.

**Live SMS (only if you have a Semaphore account)**
- [ ] Follow "Testing live mode once" in `docs/USER-GUIDE.md` with your own number.
- [ ] Live search: on Orders, Customers and Inventory type without pressing Enter; the list updates once after a short pause, the cursor stays in the box, clearing the box restores the list, and the active tab, filters and sort are kept.
- [ ] Order Details, Production Progress: the passed stage is green with a check and says Completed, the current one is amber and says Current, the next one is grey and says Upcoming; Back to In Progress updates them; a Claimed order says production and release are complete.
- [ ] New badge: a just-created order shows "New" beside its number on Orders and the Dashboard; it is gone after Claimed.
- [ ] Pop-ups: type in Add Customer, click outside (it stays), press Escape (you are asked); Cancel on an untouched pop-up closes at once.
- [ ] Sorting: an ordinary order due 8 Dec appears before a Rush order due 15 Dec on the Kanban, Orders (Most urgent) and My Work.
- [ ] Navigation: click through the sidebar; the header and sidebar stay, the highlight and browser title change, Back and Forward work. Let the session expire (or sign out in another tab) and click a link: you are sent to Sign In, not shown a broken page.

## Results of the final preparation round

Recorded honestly: what ran, what passed, and what could not be run in the preparation environment (a Linux sandbox with an isolated PostgreSQL 16, no internet access for packages, no Windows, no phone).
To run the tests there, a small stand-in for the `psycopg` driver (calling PostgreSQL's own `libpq`) and for `segno` was used. **Those stand-ins are not part of the project.**

| Check | Result |
|---|---|
| `pytest`, whole suite (244 tests), isolated PostgreSQL 16, stand-in driver | Executed, passed: 244 passed, 0 failed |
| Browser suites (headless Chromium: navigation, regression, Kanban, live search, modals, production progress): 31, 45, 19, 31, 20, 16, 34 and 10 checks | Executed, passed: 0 failures |
| Browser check of the offline queue: offline tap, retry while offline, reconnect, repeated request id, signed-out phone, order changed by someone else, order reassigned | Executed, passed after one fix (a tap made while online but signed out was not kept; now it is) |
| Console check: font preload warning | Executed. Before: 2 warnings and 4 font requests. After: 0 warnings, 2 requests |
| Console check: HTTP 422 on `/customers/new` | Executed. It is the intended answer to invalid input (the pop-up stays open and keeps what was typed); no code change |
| `database/migrations/002_verify.sql` and `003_verify.sql` on a database built only from `schema.sql` | Executed, passed: 10 PASS each |
| Demonstration seed: 60 integrity and coverage checks, run twice with the same result | Executed, passed: 60 of 60 |
| `scripts/check_css_classes.py`, `compileall` | Static checks, passed |
| Production set-up: empty database, accounts for each role, role restrictions, tailor-without-record warning | Executed, passed in the sandbox |
| LAN launcher: debugger console unreachable (404) while `FLASK_DEBUG=1` | Executed, passed in the sandbox |

Still to be done on your own machines (not executed, so not claimed):

| Item | Needs |
|---|---|
| Whole test suite with the real `psycopg` and `segno` packages | Your Windows PC (`pip install -r requirements.txt`) |
| `init_database.py`, `create_demo_accounts.py`, `seed_demo.py`, `create_user.py` against your PostgreSQL installation | Your Windows PC and PostgreSQL |
| Scanning a QR code with a physical phone on the same Wi-Fi, firewall rule, tailor sign-in on the phone | A smartphone |
| Offline behaviour on a real phone with a real signal loss | A smartphone |
| Printing the job slip on paper; Edge, Firefox and Safari | Printer, other browsers |
| Live SMS delivery through Semaphore | Semaphore account and credit |
| HTTPS deployment | A production server (not part of this project) |

The sort rule (earliest deadline first, Rush only as the tiebreaker) still awaits confirmation from the client.
