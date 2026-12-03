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
| `views/tailor_work.py` | The tailor's own orders. |
| `views/coming_soon.py` | Temporary pages until each module is built. Delete when replaced. |
| `templates/` | `base.html` (head), `layout.html` (shell), `_sidebar.html`, `_header.html`, `_macros.html`, one file per page. |
| `static/` | `tahian.css` (generated Tailwind), `app.js` (icons only), fonts, logo, Alpine, Lucide. |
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
