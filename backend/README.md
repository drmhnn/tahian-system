# TahiAN — Flask + PostgreSQL (Phase 5: QR job slips, steadier navigation)

Tailoring management system for Morsons HOME Industries (CCC181 / ISY108).

**Production workflow (the only one in the app): In Progress → Ready for Pickup → Claimed.**
There are no Cutting, Sewing or Fitting stages anywhere in the running application.

What works now (tested, see `docs/STATUS.md` for the honest detail): login and roles (Owner, Staff, Tailor), Dashboard,
Customers and measurement history, Orders (quantity, Rush, due date, leave unassigned), Payments and balances, Order Details,
printable job slip, three-column Kanban, Tailor workspace (own orders, "Mark Ready for Pickup"), Manage Tailors (Owner),
Inventory (add, restock, adjust, stock history), **Reports with CSV export (Owner only)** and **global search** in the header.
Phase 4 added the **automatic pickup SMS** (simulation by default, see `docs/SMS.md`), a **Most urgent** sort and a **Rush only** filter on Orders,
the **Ctrl+K / Cmd+K** search shortcut, and a minimal **offline queue** for the Tailor's "Mark Ready for Pickup" (`docs/OFFLINE.md`).
Phase 5 added a **real QR code on the job slip** (scan → sign in → order → press "Mark Ready for Pickup"; `docs/QR.md`), clickable Dashboard rows, a direct link from each Ready-for-Pickup entry to its order, icons drawn on the server so pages no longer flash, and small visual refinements.
**Not built yet:** material allocation/deduction (waiting for client rules, `docs/MATERIALS.md`), a full offline-first app.

## Upgrading from Phase 4 (no database change)

Phase 5 needs **no migration**: do not drop, reseed or re-run anything. Replace the project files, keep your `.env`, run `pip install -r requirements.txt` (new package: `segno`, makes the QR code),
and add `APP_BASE_URL` from `.env.example` (default `http://127.0.0.1:5000` works on your own PC). To scan a slip with a phone read `docs/QR.md`.

## Upgrading from Phase 3 (run ONE small migration)

Phase 4 needs `database/migrations/003_pickup_sms.sql` (adds two columns to `notification_logs`; deletes and rewrites nothing). Follow `docs/DATABASE-SETUP.md`
(section "Phase 4"), then `003_verify.sql` (10 PASS). Do not drop or reseed `tahian_db`. Then replace the project files, keep your `.env`, add the new SMS lines
from `.env.example` (optional: simulation is the default) and run `python app.py`.
(The older Phase 2 migration `002_three_stage_workflow.sql` is only for databases that still have the old stages.)

## IMPORTANT for an existing database: run the migration first

Your `tahian_db` still has the old stages. **Do not drop or reseed it.** Follow `docs/DATABASE-SETUP.md`, section A:
run `database/migrations/002_three_stage_workflow.sql`, then `database/migrations/002_verify.sql`. Nothing is deleted.
`python scripts/check_setup.py` tells you if the migration is still missing.

## Windows setup (PowerShell, in the project folder)

1. **Database.** See above. Nothing in this project recreates, drops or reseeds `tahian_db`.
2. **Virtual environment**
   ```
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks the script: `Set-ExecutionPolicy -Scope Process Bypass`, then activate again.
3. **Install packages**: `pip install -r requirements.txt`
4. **Settings.** `copy .env.example .env`, then edit `.env`:
   - `SECRET_KEY`: run `python -c "import secrets; print(secrets.token_hex(32))"` and paste the result.
   - `DATABASE_URL`: use your PostgreSQL password. Special characters must be URL-encoded (`@` → `%40`, `#` → `%23`, `/` → `%2F`).
   - To see the seeded demo figures (orders due 2026-10-28) set `DEMO_DATE=2026-10-28`. **For the final/real version leave `DEMO_DATE=` empty**
     (the real Asia/Manila date is then used everywhere and the orange demo banner disappears). Nothing in the database is changed by this.
   - SMS: leave `SMS_MODE=simulation` until you have followed `docs/SMS.md` (no real text is sent in simulation mode).
5. **Check the connection** (read-only): `python scripts/check_setup.py`
6. **Run**: `python app.py` (or `flask --app app run --debug`), then open http://127.0.0.1:5000
7. **Demo sign-ins** (password `TahiAN-demo-2026!`): `demo_owner`, `demo_staff`, `demo_tailor`, `demo_tailor2`. Local practice only.
8. **Tests**: `python -m pytest`. They use `DATABASE_URL` and the seeded demo data, and remove every row they create.
   Run them only against your practice database, never a database with real customer data.

## Real accounts (no public registration)

```
python scripts/create_user.py       # new owner / staff / tailor account
python scripts/reset_password.py    # new password for an existing account
```
Before real use create your own owner account, then disable the demo accounts in pgAdmin:
`UPDATE users SET is_active = false WHERE username LIKE 'demo\_%';`
A Tailor must also be linked to a login: Owner → Manage Tailors → Add/Edit tailor → "Login account".

## Optional: limited database login

`database/migrations/001_optional_app_role.sql` creates `tahian_app`, which can read, add and update rows but cannot delete rows or
change tables. The application never deletes rows, so it works with this login. Edit the password text in the file first.

## Rebuilding the stylesheet (only if you add new Tailwind classes)

`static/tahian.css` is generated. Every template only uses classes it already contains (`python scripts/check_css_classes.py` verifies that).
If you add new classes, rebuild: `npx --yes tailwindcss@3.4.17 --config tailwind/theme.js --input tailwind/styles.css --output static/tahian.css`

## More documents

`docs/DATABASE-SETUP.md` (pgAdmin steps) · `docs/STATUS.md` (what is done, tested, missing, decisions to approve) ·
`docs/CHANGES.md` (files added/modified/removed) · `docs/PROJECT-GUIDE.md` (file guide and key functions for the code defense) ·
`docs/MANUAL-CHECKLIST.md` (what to click through on your PC and phone) · `docs/PHASE3-REPORT.md`, `docs/PHASE4-REPORT.md` (reports) ·
`docs/QR.md` (job-slip QR and phone testing) · `docs/PHASE5-REPORT.md` (report) · `docs/SMS.md` (pickup SMS) · `docs/OFFLINE.md` (offline queue) · `docs/MATERIALS.md` (material deduction, pending client rules).

Optional scheduled job (only needed once SMS is live): `python scripts/retry_sms.py` every 10 minutes (see `docs/SMS.md` §6).
One real test text: `python scripts/send_test_sms.py 09XXXXXXXXX` (see `docs/SMS.md` §8).
