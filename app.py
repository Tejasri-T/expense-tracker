from flask import Flask, render_template, request, redirect, url_for, session, g, abort
from database.db import init_db, seed_db, get_db, CATEGORIES
from database.queries import (
    get_user_by_id,
    get_summary_stats,
    get_recent_transactions,
    get_category_breakdown,
    insert_expense,
    get_expense_by_id,
    update_expense,
    delete_expense,
)
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")

with app.app_context():
    init_db()
    seed_db()


def get_current_user():
    """Get current logged-in user from session."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db()
    try:
        user = conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        return user
    finally:
        conn.close()


@app.before_request
def load_user():
    """Load current user into g.user for all templates."""
    g.user = get_current_user()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    # Redirect logged-in users to landing
    if g.user:
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template("register.html")

    # POST handling
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    # Validation
    error = None
    if not name:
        error = "Full name is required"
    elif len(name) > 100:
        error = "Name must be 100 characters or less"
    elif not email:
        error = "Email address is required"
    elif "@" not in email or "." not in email:
        error = "Invalid email format"
    elif len(email) > 255:
        error = "Email must be 255 characters or less"
    elif not password:
        error = "Password is required"
    elif len(password) < 8:
        error = "Password must be at least 8 characters"

    if error:
        return render_template("register.html", error=error)

    # Hash password
    password_hash = generate_password_hash(password)

    # Insert user
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, password_hash)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return render_template("register.html", error="Email already registered")
    finally:
        conn.close()

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    # Redirect logged-in users to landing
    if g.user:
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template("login.html")

    # POST handling
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    # Validation
    error = None
    if not email:
        error = "Email address is required"
    elif not password:
        error = "Password is required"

    if error:
        return render_template("login.html", error=error)

    # Look up user
    conn = get_db()
    try:
        user = conn.execute(
            "SELECT id, password_hash FROM users WHERE email = ?",
            (email,)
        ).fetchone()
    finally:
        conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return render_template("login.html", error="Invalid email or password")

    # Success: create session
    session["user_id"] = user["id"]
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


import re
from datetime import date, timedelta, datetime


def _validate_date(date_str):
    """Validate date string in YYYY-MM-DD format and return date object or None."""
    if not date_str:
        return None
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
        return None
    try:
        dt = date.fromisoformat(date_str)
        # Clamp to reasonable bounds (year 2000-2100)
        if dt.year < 2000 or dt.year > 2100:
            return None
        return dt
    except ValueError:
        return None


def _get_preset_dates(preset):
    """Calculate start_date and end_date for preset options."""
    today = date.today()
    if preset == "this_month":
        start = today.replace(day=1)
        # Last day of current month
        if today.month == 12:
            end = today.replace(year=today.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            end = today.replace(month=today.month + 1, day=1) - timedelta(days=1)
        return start, end
    elif preset == "this_year":
        start = today.replace(month=1, day=1)
        end = today.replace(month=12, day=31)
        return start, end
    elif preset == "last_3_months":
        end = today
        # 3 calendar months including current month
        month = today.month - 2
        year = today.year
        if month <= 0:
            month += 12
            year -= 1
        start = today.replace(year=year, month=month, day=1)
        return start, end
    elif preset == "last_6_months":
        end = today
        # 6 calendar months including current month
        month = today.month - 5
        year = today.year
        if month <= 0:
            month += 12
            year -= 1
        start = today.replace(year=year, month=month, day=1)
        return start, end
    elif preset == "last_30_days":
        end = today
        start = today - timedelta(days=29)
        return start, end
    return None, None


@app.route("/profile")
def profile():
    if not g.user:
        return redirect(url_for("login"))

    user_id = g.user["id"]

    # Get and validate date filter parameters
    start_date_str = request.args.get("start_date", "").strip()
    end_date_str = request.args.get("end_date", "").strip()
    preset = request.args.get("preset", "").strip()

    start_date = None
    end_date = None
    active_preset = None
    filter_error = None

    # Handle preset (calculates dates server-side)
    if preset in ("this_month", "this_year", "last_3_months", "last_6_months", "last_30_days"):
        start_date, end_date = _get_preset_dates(preset)
        active_preset = preset
    # Handle custom date range
    elif start_date_str or end_date_str:
        start_date = _validate_date(start_date_str)
        end_date = _validate_date(end_date_str)

        if start_date_str and not start_date:
            filter_error = "Invalid start date format. Use YYYY-MM-DD."
        elif end_date_str and not end_date:
            filter_error = "Invalid end date format. Use YYYY-MM-DD."
        elif start_date and end_date and start_date > end_date:
            filter_error = "Start date must be before or equal to end date."

        # If validation failed, ignore filter and show all time
        if filter_error:
            start_date = None
            end_date = None

    # Convert to ISO format strings for SQL queries
    start_date_sql = start_date.isoformat() if start_date else None
    end_date_sql = end_date.isoformat() if end_date else None

    # Max date for date input validation (today)
    max_date = date.today().isoformat()

    # Fetch all data from database with date filter
    user_info = get_user_by_id(user_id)
    summary_stats = get_summary_stats(user_id, start_date_sql, end_date_sql)
    transactions = get_recent_transactions(user_id, limit=10, start_date=start_date_sql, end_date=end_date_sql)
    categories = get_category_breakdown(user_id, start_date_sql, end_date_sql)

    # Format total_spent for display
    total_spent_display = f"{summary_stats['total_spent']:,.2f}"

    # Determine active preset for UI
    if not active_preset and (start_date or end_date):
        active_preset = "custom"

    return render_template("profile.html",
                           name=user_info["name"],
                           email=user_info["email"],
                           member_since=user_info["member_since"],
                           total_spent=total_spent_display,
                           transaction_count=summary_stats["transaction_count"],
                           top_category=summary_stats["top_category"],
                           transactions=transactions,
                           categories=categories,
                           active_preset=active_preset,
                           filter_start_date=start_date_sql or "",
                           filter_end_date=end_date_sql or "",
                           filter_error=filter_error,
                           max_date=max_date)


@app.route("/analytics")
def analytics():
    if not g.user:
        return redirect(url_for("login"))
    return render_template("analytics.html")


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not g.user:
        return redirect(url_for("login"))

    today_str = date.today().isoformat()

    if request.method == "GET":
        return render_template("add_expense.html", categories=CATEGORIES, today=today_str)

    # POST handling
    amount_raw = request.form.get("amount", "").strip()
    category = request.form.get("category", "").strip()
    date_raw = request.form.get("date", "").strip()
    description_raw = request.form.get("description", "").strip()

    error = None
    amount = None

    # Validate amount
    if not amount_raw:
        error = "Amount is required"
    else:
        try:
            amount = float(amount_raw)
            if amount <= 0:
                error = "Amount must be greater than 0"
        except ValueError:
            error = "Amount must be a valid number"

    # Validate category
    if not error:
        if not category:
            error = "Category is required"
        elif category not in CATEGORIES:
            error = "Invalid category selected"

    # Validate date - use _validate_date helper for bounds checking
    if not error:
        if not date_raw:
            error = "Date is required"
        else:
            parsed_date = _validate_date(date_raw)
            if not parsed_date:
                error = "Invalid date. Use YYYY-MM-DD between 2000 and 2100."

    # Validate description length
    if not error:
        if len(description_raw) > 200:
            error = "Description must be 200 characters or less"

    if error:
        return render_template(
            "add_expense.html",
            error=error,
            categories=CATEGORIES,
            amount=amount_raw,
            category=category,
            date=date_raw,
            description=description_raw,
            today=today_str,
        )

    description = description_raw if description_raw else None
    try:
        insert_expense(g.user["id"], amount, category, date_raw, description)
    except ValueError as e:
        return render_template(
            "add_expense.html",
            error=str(e),
            categories=CATEGORIES,
            amount=amount_raw,
            category=category,
            date=date_raw,
            description=description_raw,
            today=today_str,
        )

    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not g.user:
        return redirect(url_for("login"))

    # Get the expense, ensuring ownership
    expense = get_expense_by_id(id, g.user["id"])
    if not expense:
        abort(404)

    if request.method == "GET":
        return render_template("edit_expense.html", expense=expense, categories=CATEGORIES)

    # POST handling
    amount_raw = request.form.get("amount", "").strip()
    category = request.form.get("category", "").strip()
    date_raw = request.form.get("date", "").strip()
    description_raw = request.form.get("description", "").strip()

    error = None
    amount = None

    # Validate amount
    if not amount_raw:
        error = "Amount is required"
    else:
        try:
            amount = float(amount_raw)
            if amount <= 0:
                error = "Amount must be greater than 0"
        except ValueError:
            error = "Amount must be a valid number"

    # Validate category
    if not error:
        if not category:
            error = "Category is required"
        elif category not in CATEGORIES:
            error = "Invalid category selected"

    # Validate date - use _validate_date helper for bounds checking
    if not error:
        if not date_raw:
            error = "Date is required"
        else:
            parsed_date = _validate_date(date_raw)
            if not parsed_date:
                error = "Invalid date. Use YYYY-MM-DD between 2000 and 2100."

    # Validate description length
    if not error:
        if len(description_raw) > 200:
            error = "Description must be 200 characters or less"

    if error:
        return render_template(
            "edit_expense.html",
            error=error,
            expense=expense,
            categories=CATEGORIES,
            amount=amount_raw,
            category=category,
            date=date_raw,
            description=description_raw,
        )

    description = description_raw if description_raw else None
    try:
        update_expense(id, g.user["id"], amount, category, date_raw, description)
    except ValueError as e:
        return render_template(
            "edit_expense.html",
            error=str(e),
            expense=expense,
            categories=CATEGORIES,
            amount=amount_raw,
            category=category,
            date=date_raw,
            description=description_raw,
        )

    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"], endpoint="delete_expense")
def delete_expense_route(id):
    if not g.user:
        return redirect(url_for("login"))

    # Verify ownership - returns None if not found or wrong user
    expense = get_expense_by_id(id, g.user["id"])
    if not expense:
        abort(404)

    delete_expense(id, g.user["id"])
    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
