# TahiAN — Flask + PostgreSQL (Phase 1 checkpoint)

Tailoring workflow management system for Morsons HOME Industries (CCC181 / ISY108).
This checkpoint contains the **backend foundation**: real login, role permissions, CSRF protection,
the shared page layout, and a Dashboard and Tailor workspace that read from PostgreSQL.
Other screens still show a "not connected yet" page. See `docs/STATUS.md` for exactly what is done.

## Windows setup (PowerShell, in the project folder)

1. **Database.** `tahian_db` already has `schema.sql`, `seed.sql` and `verify.sql` applied. Nothing in this
   project recreates, drops or reseeds it.
2. **Virtual environment**
   ```
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks the script: `Set-ExecutionPolicy -Scope Process Bypass`, then activate again.
3. **Install packages**
   ```
   pip install -r requirements.txt
   ```
   If this fails on Python 3.14, send the error text (the psycopg line is the one to check).
4. **Settings.** `copy .env.example .env`, then edit `.env`:
   - `SECRET_KEY`: run `python -c "import secrets; print(secrets.token_hex(32))"` and paste the result.
   - `DATABASE_URL`: use your PostgreSQL password. Special characters in a password must be URL-encoded
     (`@` becomes `%40`, `#` becomes `%23`, `/` becomes `%2F`).
   - To see the seeded demo figures (orders due 2026-10-28) set `DEMO_DATE=2026-10-28`. Leave it empty for real use.
5. **Check the connection** (read-only): `python scripts/check_setup.py`
6. **Run**: `flask --app app run --debug`, then open http://127.0.0.1:5000
7. **Demo sign-ins** (password `TahiAN-demo-2026!` for all): `demo_owner`, `demo_staff`, `demo_tailor`, `demo_tailor2`.
   These are for local practice only. See "Real accounts" below.
8. **Tests**: `python -m pytest`  (reads `DATABASE_URL`; the test that creates a temporary account deletes it again.)

## Real accounts (no public registration)

```
python scripts/create_user.py       # new owner / staff / tailor account
python scripts/reset_password.py    # new password for an existing account
```
Before real use, create your own owner account, then disable the demo accounts in pgAdmin:
`UPDATE users SET is_active = false WHERE username LIKE 'demo\_%';`

## Optional: limited database login

`database/migrations/001_optional_app_role.sql` creates `tahian_app`, which can read, add and update
rows but cannot delete rows or change tables. Edit the password text in the file first, run it once in pgAdmin,
and use that login in `DATABASE_URL`. It does not change any existing data.

## Rebuilding the stylesheet (only if you add new Tailwind classes)

`static/tahian.css` is generated. This checkpoint only uses classes it already contains
(`python scripts/check_css_classes.py` verifies that). If you add new classes, rebuild from the project folder:
```
npx --yes tailwindcss@3.4.17 --config tailwind/theme.js --input tailwind/styles.css --output static/tahian.css
```

## Folder guide

See `docs/PROJECT-GUIDE.md` (beginner explanation of every file and the key functions).
