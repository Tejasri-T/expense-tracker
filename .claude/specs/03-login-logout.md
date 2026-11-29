# Spec: Login and Logout

## Overview

Implement the user login and logout flow so registered users can access their Spendly account. The GET `/login` route already renders the login form template. This step adds the POST handler to verify credentials using `werkzeug.security.check_password_hash`, establish a session with the user's ID, and redirect to the landing page on success. Invalid credentials show an inline error. The `/logout` route clears the session and redirects to landing. This completes Step 3 of the Spendly roadmap and establishes the session foundation for Step 4 (Profile) and all expense-tracking features.

## Depends on

- Step 1 (Database Setup) — `users` table exists with `password_hash`, `get_db()` is implemented
- Step 2 (Registration) — `POST /register` works, users can be created, `app.secret_key` is set, `werkzeug.security.generate_password_hash` and `check_password_hash` are available

## Routes

- `GET /login` — renders `login.html` (already implemented)
- `POST /login` — processes login form, verifies password, creates session — **public**
- `GET /logout` — clears session, redirects to landing — **logged-in**

## Database changes

No database changes. The `users` table schema from Step 1 already supports login:
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `name` TEXT NOT NULL
- `email` TEXT UNIQUE NOT NULL
- `password_hash` TEXT NOT NULL
- `created_at` TEXT DEFAULT (datetime('now'))

## Templates

- **Modify:** `templates/login.html` — ensure error display works with `{{ error }}` variable passed from route (already has `{% if error %}` block), verify form action uses `url_for('login')`

## Files to change

- `app.py` — add POST `/login` route handler, add `/logout` route handler, import `check_password_hash` from `werkzeug.security`, import `session` from `flask`, import `get_db` from `database.db` (already imported)
- `templates/login.html` — verify error handling works, ensure form action uses `url_for('login')`

## Files to create

- None

## New dependencies

No new dependencies. Uses existing:
- `sqlite3` (standard library)
- `werkzeug.security` (already in requirements.txt for `generate_password_hash`, `check_password_hash`)
- `flask` (session support built-in)

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only — never f-strings in SQL
- Passwords verified with `werkzeug.security.check_password_hash`
- `app.secret_key` must be set in `app.py` (already done for Step 2)
- Server-side validation must check:
  1. Both email and password are non-empty
  2. Email exists in database
  3. Password matches hash using `check_password_hash`
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Route functions: one responsibility only — fetch data, render template, done
- DB queries: always use parameterized queries (`?` placeholders)
- Error handling: use `abort()` for HTTP errors, not bare `return "error string"`
- Never hardcode URLs in templates — always use `url_for()`
- Never put DB logic in route functions — keep it in `database/db.py` (add helper if needed)
- Session stores only `user_id` — no sensitive data

## Definition of done

- [ ] `POST /login` route exists in `app.py`
- [ ] Form submission validates: email and password both present
- [ ] Email lookup uses parameterized query
- [ ] Password verified with `check_password_hash`
- [ ] On success: `session['user_id'] = user.id` set, redirect to `/` (using `url_for('landing')`)
- [ ] On failure: re-render `login.html` with error message via `{{ error }}`
- [ ] `GET /logout` route exists in `app.py`
- [ ] Logout clears session with `session.clear()` and redirects to `/` (using `url_for('landing')`)
- [ ] App starts without errors
- [ ] Manual test: login with demo user (demo@spendly.com / demo123) → redirected to landing → session contains user_id
- [ ] Manual test: login with wrong password → shows error on form
- [ ] Manual test: login with non-existent email → shows error on form
- [ ] Manual test: logout → redirected to landing → session cleared