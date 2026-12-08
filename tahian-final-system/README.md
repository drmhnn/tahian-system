# TahiAN

TahiAN is a tailoring management system for Morsons HOME Industries, built for the CCC181 / ISY108 course project. It replaces paper job orders
with one web application for customers, measurements, orders, payments, production, inventory and reports.

## Main features

- Sign-in for three roles: Owner, Staff and Tailor.
- Customers with versioned measurement history (individual and bulk customers, custom garments).
- Orders with quantity, deadline, Rush flag, optional tailor assignment, partial payments and outstanding balances.
- Production board with three stages: In Progress, Ready for Pickup, Claimed.
- Tailor workspace for phones: each tailor sees only the orders assigned to them.
- Printable job slip with a QR code that opens the order on a tailor's phone.
- Pickup SMS when an order first becomes Ready for Pickup (simulation by default).
- Inventory with stock movement history.
- Reports with CSV export (Owner only), global search and keyboard shortcuts (Ctrl+K / Cmd+K).

## Technologies

Python 3 with Flask, PostgreSQL through psycopg 3 (no ORM), Jinja2 templates, Alpine.js, Tailwind CSS (compiled to `static/tahian.css`),
segno (QR codes) and Lucide icon drawings (inserted by the server, `icons.py`). Tests use pytest. HTMX (page navigation), Alpine.js and the license notices are stored in `static/assets/vendor/`.

## User roles

| Role | Can do |
|---|---|
| Owner | Everything, including Reports, Manage Tailors, Rush changes and undoing a claim. |
| Staff | Customers, orders, payments, inventory, assigning tailors, moving orders between stages. No Reports or Manage Tailors. |
| Tailor | Sees only their own assigned orders and can mark them Ready for Pickup. |

## Installation (Windows, PowerShell)

Run the commands from the project folder, the one that contains `app.py` and `requirements.txt`.

### From GitHub (a new computer)

```
git clone <the repository address> tahian-flask
cd tahian-flask
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Requirements: Python 3.11 or newer, PostgreSQL 16 (or a recent version) with its login password, Git. If PowerShell blocks the activation script: `Set-ExecutionPolicy -Scope Process Bypass`.
Edit `.env`: set `SECRET_KEY` (`python -c "import secrets; print(secrets.token_hex(32))"`) and `DATABASE_URL` (a special character in the password must be URL-encoded, `@` becomes `%40`).
Then create a database as described below. The installed packages are listed in `requirements.txt`; the front-end libraries (HTMX, Alpine.js) are included in `static/assets/vendor/` with their licenses, so no internet access is needed to run the site.

### On the computer where the project already works

Use the existing virtual environment. Do **not** recreate it, and do not reset or re-migrate `tahian_db`:

```
.venv\Scripts\Activate.ps1
python scripts/check_setup.py
```

### Three ways to use the database (details and every step: `docs/DATABASE-SETUP.md`)

| Purpose | Database | Commands |
|---|---|---|
| Development (what you already have) | `tahian_db` | nothing to do; never touched by the new scripts |
| Recorded demonstration | `tahian_demo_db` | `python scripts/init_database.py demo`, then `python scripts/create_demo_accounts.py`, then `python scripts/seed_demo.py` |
| Clean production-style database | `tahian_production_db` | `python scripts/init_database.py production`, then `python scripts/create_user.py` for each person |

Neither new database needs a migration, because `database/schema.sql` already contains everything the migrations add.

## Starting the application

Development (debug mode, this computer only):

```
python app.py
```

Open http://127.0.0.1:5000. For the demonstration database, copy `.env.demo.example` to `.env.demo`, fill it in, and in the same window:

```
$env:TAHIAN_ENV_FILE = ".env.demo"
python app.py
```

To open the site from a phone for the QR job-slip demonstration, use `python scripts/run_lan.py` and follow "Opening a job slip from a smartphone" in `docs/USER-GUIDE.md` (the debugger stays off).

Sign-ins: the practice database `tahian_db` has `demo_owner`, `demo_staff`, `demo_tailor`, `demo_tailor2` (password `TahiAN-demo-2026!`, fictional, local practice only).
`tahian_demo_db` has its own accounts with generated passwords saved to `demo-accounts.private.txt` (never share or upload it). Real accounts are made with `python scripts/create_user.py`; there is no registration page.

## Documentation

- `docs/DATABASE-SETUP.md`: development, demonstration and production databases, accounts, upgrading an existing database, table guide.
- `docs/USER-GUIDE.md`: roles and workflows, accounts, SMS, QR codes and phone access, offline behaviour, preparing for real use.
- `docs/TESTING.md`: running the automated tests safely, manual checklist, results of the final round and what still needs your own computer or phone.
- `docs/PROJECT-GUIDE.md`: how the code is organised, key ideas for the technical defense, open decisions.

## Known limitations

- SMS is sent only in simulation mode until a Semaphore account and key are configured. Real delivery has not been tested, and "accepted" by the provider is not "delivered". Live mode refuses the fictional `0900` demonstration numbers.
- Scanning a printed job slip with a physical smartphone and printing on paper have not been tested.
- Offline support covers only the Tailor's "Mark Ready for Pickup" button on a page that is already open (queue, automatic sync, duplicate protection and sign-in handling were checked in a browser; not on a real phone).
- Material allocation and automatic stock deduction are not implemented; the client has not confirmed the rules (`docs/PROJECT-GUIDE.md`).
- `tahian_db` uses a fixed date (`DEMO_DATE`); `tahian_demo_db` uses dates relative to the day it was seeded, so seed it again on the day you record. The production database starts empty (`docs/DATABASE-SETUP.md`).
- The earliest-deadline-first sort (Rush only as the tiebreaker) is a proposed rule that awaits the client's confirmation.
- Navigation uses the local HTMX library (`static/assets/vendor/htmx-2.0.11.min.js`, 0BSD license). The sidebar and header stay on screen; only the page content and the highlighted menu item are replaced, and Back, Forward, Refresh and direct addresses work. The server still sends the whole page, so every link also works without JavaScript. See `docs/PROJECT-GUIDE.md`.
  where this version was prepared. A Kanban move no longer reloads the page; the board is redrawn after the server confirms the move.
- The application is not deployed and the production database is only prepared, not client-approved. Real use needs a production web server with HTTPS, backups and a fixed `APP_BASE_URL`.

## Rebuilding the stylesheet

`static/tahian.css` is generated from `tailwind/styles.css` and `tailwind/theme.js`. Rebuild it only after adding new Tailwind classes to a template:

```
npx --yes tailwindcss@3.4.17 --config tailwind/theme.js --input tailwind/styles.css --output static/tahian.css
python scripts/check_css_classes.py
```

## Licenses

TahiAN's own code is the course project of its authors. Third-party files and their license texts are in `static/assets/vendor/` (HTMX, 0BSD; Alpine.js, MIT; Lucide icons, ISC with the Feather MIT notice) and `static/assets/fonts/` (Inter and Plus Jakarta Sans, SIL Open Font License 1.1; the license texts are beside the font files).
Python packages (Flask, psycopg, python-dotenv, tzdata, segno, pytest) keep their own licenses and are installed from `requirements.txt`; they are not copied into this repository.
