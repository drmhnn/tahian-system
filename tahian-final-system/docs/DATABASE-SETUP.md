# Database setup

Use PowerShell from the project folder (the one that contains `app.py`) with the virtual environment already activated (`.venv\Scripts\Activate.ps1`).
Do not recreate the virtual environment and do not rerun migrations on a database that works. Nothing below touches `tahian_db`.
The scripts in `scripts/` choose the database **by name**, never by what `.env` points at, so a wrong `.env` cannot send demonstration data to the wrong place.

## Four databases

| Database | Contents | Use |
|---|---|---|
| `tahian_db` | Your existing development database and everything entered during testing | Development. **Keep it.** The new scripts never delete, reset or reseed it. |
| `tahian_demo_db` | About 50 fictional customers, 100 orders, 5 active tailors and the matching records, made by `seed_demo.py` | The recorded presentation |
| `tahian_production_db` | The complete schema and nothing else (no fictional data, no demonstration accounts) | The prepared clean database for real use. Not deployed and not client-approved. |
| `tahian_test` | A disposable copy that the automated tests overwrite | `docs/TESTING.md`. Never use it for anything else. |

Keep them separate. `schema.sql` accepts any database whose name starts with `tahian`. `seed.sql` (the small old demonstration set used by the tests)
refuses every database except `tahian_db` and `tahian_test`, and `seed_demo.py` works only on `tahian_demo_db`.

## What the setup scripts need from `.env`

`DATABASE_URL` in your normal `.env` supplies the PostgreSQL **login** (user, password, host, port). The scripts replace only the database name.
That login must be allowed to create databases (the `postgres` account is). To run the **application** against another database without editing `.env`,
point `TAHIAN_ENV_FILE` at a different settings file for the current PowerShell window only:

```
$env:TAHIAN_ENV_FILE = ".env.demo"          # use the demonstration settings
Remove-Item Env:TAHIAN_ENV_FILE             # back to the normal .env
```

Create `.env.demo` and `.env.production` by copying `.env.demo.example` and `.env.production.example` and filling in `SECRET_KEY` and the password.
They are ignored by Git. Every script prints the database, host, port and user it is about to use (never the password), so check that line each time.

## Small test fixtures (`seed.sql`)

`seed.sql` holds a handful of fictional records (`demo_owner`, `demo_staff`, `demo_tailor`, `demo_tailor2`, password `TahiAN-demo-2026!`) that the automated tests rely on.
It exists only in `tahian_db` and `tahian_test`. The recorded demonstration uses `tahian_demo_db` above, with its own accounts and generated passwords.
Fictional phone numbers must never receive a real SMS: in live mode TahiAN refuses to send to numbers that start with `0900`.
