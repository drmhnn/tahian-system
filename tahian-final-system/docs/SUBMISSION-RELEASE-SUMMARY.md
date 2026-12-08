# TahiAN submission release: implementation summary

Final database, account and deployment preparation, for the recorded CCC181 presentation (due December 14, 2026, 11:59 PM Philippine time).
No refactoring, no line-count target, no frontend redesign. `tahian_db` was never touched.

**How to read the test results.** "Executed" means it ran in the preparation environment: a Linux sandbox with an isolated PostgreSQL 16 and a small stand-in for the `psycopg` driver (not part of the project).
"Needs you" means it could not be run there and has **not** been verified.

## 1. Order ID search fix
Orders search compared the typed text with the whole number, so `104` or `ord` found nothing. It now matches any part of the number shown on screen (`ORD 1041`), ignoring spaces and hyphens, and still matches customer names.
`%` and `_` are literal. File: `views/orders.py`. New test: `test_orders_search_matches_part_of_the_shown_order_id`. Executed, passed.

## 2. Browser console findings
- **Preload warning:** the font preload links carried a `?v=` version the stylesheet's own font request does not have, so each font downloaded twice and the preload was reported unused. Fixed in `templates/base.html`. Chromium: 2 warnings and 4 font requests before; 0 warnings and 2 requests after.
- **HTTP 422 on `/customers/new`:** not a bug. It is the intended answer to invalid input: the pop-up stays open, typed values are kept, messages show, no customer is created (5 before, 5 after). No change.

## 3. Database initialization procedure
`scripts/init_database.py demo|production` creates the database by name (never by what `.env` says), applies `database/schema.sql` once, and refuses if the database already has tables. `--recreate` exists for the demo database only
(asks you to type its name). The schema already contains everything migrations 002 and 003 add, so no migration is applied (`002_verify.sql` and `003_verify.sql` give 10 PASS each on a schema-only database). Executed, passed.

## 4. Seeded counts (sandbox run, `tahian_demo_db`)
Users 8, tailors 6 (5 active, 1 former without login), customers 50 (40 individual, 10 bulk), measurement records 75, orders 100 (34 In Progress, 14 Ready, 52 Claimed; 14 Rush, 8 unassigned, 10 overdue, 6 due today),
payments 147, stage-log rows 226, simulated notifications 67, inventory items 25, stock-log rows 154. Reproducible (fixed seed). `seed_demo.py` runs 60 integrity and coverage checks: **60 of 60 passed**; mutation tests showed the checker catches damage.
No material deductions are invented (no `order_materials`, no `deduct` stock rows). All phone numbers start with `0900` (fictional; not verified with the telephone companies). Dates are relative to the seeding day.
Seven recent orders show the New badge (it uses the database clock, so it lasts 24 hours). Seed again on the day you record.

## 5. Demonstration accounts
`demo_owner`, `demo_staff1`, `demo_staff2`, `demo_tailor1` to `demo_tailor5`, made by `scripts/create_demo_accounts.py` with the existing `create_user()` and hashing. Random passwords (or `--shared-password`), never printed,
saved to `demo-accounts.private.txt` (ignored by Git, **excluded from the zip**). Each tailor login is linked to its own tailor record. `check_setup.py` reports an ERROR if `demo_*` accounts appear in a production-named database.

## 6. Production accounts
`scripts/init_database.py production` gives a complete empty schema: no records, no accounts. Accounts are created on the server with `python scripts/create_user.py` (owner, staff, tailor; hidden password, 10+ characters; a tailor can get the linked roster record in the same step).
No registration page and no account screen. Executed in the sandbox: owner, staff and tailor accounts; staff blocked from Reports and Manage Tailors; a tailor blocked from Orders, Reports and Inventory; a tailor login without a record produces a warning.
**Not deployed, not client-approved.**

## 7. Exact Windows commands (PowerShell, project folder, venv already active)
```
# Demonstration database
python scripts/init_database.py demo
python scripts/create_demo_accounts.py
python scripts/seed_demo.py
$env:TAHIAN_ENV_FILE = ".env.demo"      # after copying .env.demo.example to .env.demo and filling it in
python app.py
# Seed again on the day you record:
python scripts/init_database.py demo --recreate
python scripts/create_demo_accounts.py
python scripts/seed_demo.py

# Clean production-style database
python scripts/init_database.py production
$env:TAHIAN_ENV_FILE = ".env.production"
python scripts/create_user.py
python scripts/check_setup.py

Remove-Item Env:TAHIAN_ENV_FILE         # back to the normal .env
```
Do not recreate the virtual environment, reset `tahian_db`, or rerun migrations. A GitHub clone-and-install section is in `README.md`.

## 8. Smartphone QR connectivity
`scripts/run_lan.py` starts Flask on the network with the debugger off (with `FLASK_DEBUG=1` set, `/console` returned 404; in plain debug mode it returned 200). It warns when `APP_BASE_URL` is a localhost address or when `SESSION_COOKIE_SECURE=true` is used over http.
The step-by-step (same Wi-Fi, `ipconfig`, `APP_BASE_URL`, Private-only firewall rule, new slip, scan, tailor sign-in, Mark Ready, confirm in order history and the SMS record) is in `docs/USER-GUIDE.md`. Authentication, authorization and CSRF are unchanged on `/o/<id>`.
Not exposed to the internet; real use needs a production server with HTTPS. **A physical phone scan has not been tested.**

## 9. SMS configuration and limits
Existing behaviour is kept: automatic message on first Ready, message text, history, retry, duplicate prevention, simulation (default), Semaphore configuration. New: in live mode numbers starting `0900` are refused (nothing sent), so fictional numbers can never be texted.
Documented: the demo needs no account, subscription or credit; simulated (recorded only) vs accepted (provider took it) vs delivered (never claimed); `SMS_ALLOWED_RECIPIENTS` for first live tests. 48 SMS tests passed. **Live delivery was not tested.**

## 10. Offline synchronization findings
Supported: detection (`navigator.onLine` and failed requests), a per-login queue holding only order number, request id and expected stage, automatic sync on reconnect, on page open and with "Try now", duplicate protection by request id, and the server repeating every check.
Executed in Chromium with the connection switched off and on: offline tap queued (database unchanged); retry while offline stays queued; reconnect saves it with one history row and one message; a replayed request id answers "already saved"; signed out while offline stays queued and saves after sign-in;
order moved by someone else is refused and removed from the queue; order reassigned is refused and removed.
**One defect found and fixed:** a tap made while online but signed out was dropped although the screen said "still waiting". It is now queued (`templates/tailor_work.html`, regression test added).
Limits (documented): the page must already be open; only Mark Ready is queued; nothing is sent while the browser is closed; clearing browser data loses unsent taps; the server's "page has been refreshed" wording can appear next to the "reload" note. Not verified on a real phone with a real signal loss.

## 11. Actual test results
- Executed, passed: `pytest` whole suite, **244 passed, 0 failed** (earlier 229 plus 15 new).
- Executed, passed: headless-browser suites, 31 + 45 + 19 + 31 + 20 + 16 + 34 + 10 checks, 0 failures; offline browser scenarios above; console checks; seed checks 60 of 60; `002_verify`/`003_verify` 10 PASS each.
- Static, passed: `check_css_classes.py` (0 not found), `compileall`.
- Needs you (not executed): the suite with the real `psycopg` and `segno` on Windows; the set-up scripts against your own PostgreSQL; physical phone QR scan; offline on a phone; printing; other browsers; live SMS; HTTPS deployment.

## 12. Files added or modified
Added: `scripts/dbtools.py`, `init_database.py`, `create_demo_accounts.py`, `demo_people.py`, `seed_demo.py`, `run_lan.py`; `tests/test_database_setup.py`, `tests/test_lan.py`; `.env.demo.example`, `.env.production.example`; `docs/SUBMISSION-RELEASE-SUMMARY.md`.
Modified: `views/orders.py`, `templates/base.html`, `templates/tailor_work.html`, `config.py` (`TAHIAN_ENV_FILE`), `sms.py` (`0900` guard), `scripts/check_setup.py`, `create_user.py`, `reset_password.py` (print the target database), `tests/test_orders.py`, `test_sms.py`, `test_offline.py`,
`database/schema.sql` (comments and error text only), `.gitignore`, `.env.example`, `README.md`, `docs/DATABASE-SETUP.md`, `USER-GUIDE.md`, `TESTING.md`, `PROJECT-GUIDE.md`. `requirements.txt` is unchanged (no new package). License notices are unchanged and listed in the README.

## 13. Migration requirements
None. No new migration. The development database already has what it needs; new databases are built from `schema.sql`, which includes migrations 002 and 003. Nothing is applied twice.

## 14. Outstanding local verification tasks
1. Run `python -m pytest` there against `tahian_test` (real `psycopg`).
2. Run the demo and production commands above on your PostgreSQL and read the output lines; `seed_demo.py` must end with "60 of 60 checks passed".
3. Scan a QR code with a physical phone using the smartphone steps; try one offline tap on the phone.
4. Seed the demo database again on the day you record; keep `demo-accounts.private.txt` out of Git and out of the video.
5. Print a job slip; open the app in the browser you will record with.
6. Client confirmation is still pending for the earliest-deadline-first sorting rule (Rush as tiebreaker), the Semaphore provider and the offline scope.
