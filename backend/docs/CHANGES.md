# Files added, modified and removed (Phase 1 checkpoint)

Your original `tahian-system` frontend archive is untouched and remains the reference for pages not yet converted.

## Added (new authored code)
`app.py`, `config.py`, `db.py`, `security.py`, `helpers.py`, `requirements.txt`, `.env.example`, `pytest.ini`, `README.md`
`views/` — `auth.py`, `dashboard.py`, `tailor_work.py`, `coming_soon.py`
`templates/` — `base.html`, `layout.html`, `_sidebar.html`, `_header.html`, `_macros.html`, `login.html`, `dashboard.html`, `tailor_work.html`, `coming_soon.html`, `error.html`
`static/app.js` (icon drawing only, replaces the 4,215-line prototype script for these pages)
`scripts/` — `create_user.py`, `reset_password.py`, `check_setup.py`, `check_css_classes.py`
`database/migrations/001_optional_app_role.sql`
`tests/` — `conftest.py`, `test_auth.py`, `test_dashboard.py`, `test_accounts.py`
`docs/` — `PROJECT-GUIDE.md`, `STATUS.md`, `CHANGES.md`

## Moved / modified
- `assets/` → `static/assets/` (unchanged files). `tahian.css` → `static/tahian.css` (unchanged, generated).
- `styles.css`, `theme.js` → `tailwind/` (only change: Tailwind `content` paths now point at `templates/` and `static/app.js`).
- `database/schema.sql`, `seed.sql`, `verify.sql`: unchanged.
- `DATABASE-SETUP.md` → `docs/` (unchanged). `.gitignore`: Python entries added.
- `login.html` and `dashboard.html` converted to Jinja templates. Prototype demo login and localStorage code are not used by these pages.

## Not yet converted (still only in your original archive)
`orders`, `create-order`, `order-detail`, `production-kanban`, `customers`, `customer-profile`, `inventory`, `reports`, `tailors` pages, the Alpine page code in
the old `app.js`, `FRONTEND-UPDATE.md`, old `README.md`/`README.txt`. These are removed from this project only when their database-backed replacements exist.
