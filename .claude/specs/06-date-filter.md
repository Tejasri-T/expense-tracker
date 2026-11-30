# Spec: Date Filter

## Overview
Step 6 adds a date range filter to the `/profile` page so users can view their expenses, summary stats, and category breakdown for a specific time period (e.g., "This Month", "Last 3 Months", "Last 6 Months", "Custom Range"). The filter applies to all three data sections — transaction history, summary stats, and category breakdown — giving users a focused view of their spending without changing the underlying data.

## Depends on
- Step 1: Database setup (tables and `get_db()` exist)
- Step 2: Registration (users are stored in the database)
- Step 3: Login / Logout (`session["user_id"]` is set on login)
- Step 4: Profile page static UI (template already renders all sections)
- Step 5: Backend connection (live queries replace hardcoded data)

## Routes
- `GET /profile` — modified to accept optional query parameters `start_date` and `end_date` (YYYY-MM-DD format) — logged-in only
- No new routes. The existing `GET /profile` route is enhanced with filter parameters.

## Database changes
No database changes. The existing `expenses` table already has a `date` column (TEXT, ISO format YYYY-MM-DD) suitable for range filtering.

## Templates
- **Modify**: `templates/profile.html`
  - Add a filter bar above the transaction history section with preset buttons (All Time, This Month, Last 3 Months, Last 6 Months) and a custom date range picker
  - The filter bar should use `GET` method and submit to the same `/profile` URL with `start_date` and `end_date` query parameters
  - Preserve current filter state in the UI (highlight active preset, populate custom date inputs)
  - All amounts continue to use ₹ symbol

## Files to change
- `app.py` — modify the `profile()` route to accept and validate `start_date`/`end_date` query params, pass them to query helpers
- `database/queries.py` — update `get_recent_transactions`, `get_summary_stats`, and `get_category_breakdown` to accept optional `start_date` and `end_date` parameters and filter by `date BETWEEN ? AND ?`
- `templates/profile.html` — add filter bar UI with presets and custom range picker

## Files to create
None.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — never string-format values into SQL
- Foreign keys PRAGMA must be enabled on every connection (already done in `get_db()`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles
- Currency must always display as ₹ — never £ or $
- Date validation: reject invalid formats, reject `start_date > end_date`, clamp to reasonable bounds (e.g., year 2000-2100)
- Default behavior (no params): show all time (matches current Step 5 behavior)
- Preset buttons should calculate dates server-side or via JS and redirect with appropriate query params
- Query helpers in `database/queries.py` must call `get_db()` internally and close the connection before returning
- If a user has no expenses in the filtered range, summary stats should return zeros and empty lists rather than raising exceptions
- All date comparisons in SQL should use `date BETWEEN ? AND ?` with ISO format strings

## Definition of done
- [ ] Visiting `/profile` with no query params shows all expenses (same as Step 5)
- [ ] Visiting `/profile?start_date=2026-01-01&end_date=2026-01-31` shows only January 2026 expenses
- [ ] "This Month" preset filters to current calendar month
- [ ] "Last 3 Months" preset filters to last 3 calendar months
- [ ] "Last 6 Months" preset filters to last 6 calendar months
- [ ] "All Time" preset clears filters (redirects to `/profile` with no params)
- [ ] Custom date picker allows selecting any valid start/end date range
- [ ] Active filter is visually indicated in the UI (highlighted button, populated date inputs)
- [ ] Total spent, transaction count, top category, transaction list, and category breakdown all respect the active filter
- [ ] Invalid date params (bad format, start > end) are handled gracefully — ignore filter or show error
- [ ] All amounts display ₹ symbol
- [ ] Registering a new user and visiting `/profile` with any filter shows zeros/empty state — no errors