from flask import Flask, render_template, request, redirect, url_for, session, g
from database.db import init_db, seed_db, get_db
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = "dev-secret-change-in-production"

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


@app.route("/profile")
def profile():
    if not g.user:
        return redirect(url_for("login"))

    # Hardcoded data based on seed_db()
    transactions = [
        {"date": "2026-11-25", "description": "Weekend lunch and snacks", "category": "Food", "category_lower": "food", "amount": "1,500"},
        {"date": "2026-11-21", "description": "Miscellaneous expenses", "category": "Other", "category_lower": "other", "amount": "950"},
        {"date": "2026-11-17", "description": "Clothing and accessories", "category": "Shopping", "category_lower": "shopping", "amount": "2,800"},
        {"date": "2026-11-14", "description": "Movie and streaming", "category": "Entertainment", "category_lower": "entertainment", "amount": "1,200"},
        {"date": "2026-11-11", "description": "Metro and fuel", "category": "Transport", "category_lower": "transport", "amount": "1,800"},
        {"date": "2026-11-08", "description": "Pharmacy and checkup", "category": "Health", "category_lower": "health", "amount": "2,050"},
        {"date": "2026-11-05", "description": "Groceries and dining out", "category": "Food", "category_lower": "food", "amount": "3,200"},
        {"date": "2026-11-02", "description": "Electricity and water bill", "category": "Bills", "category_lower": "bills", "amount": "4,500"},
    ]

    categories = [
        {"name": "Bills", "name_lower": "bills", "amount": "4,500", "pct": 72},
        {"name": "Food", "name_lower": "food", "amount": "4,700", "pct": 52},
        {"name": "Health", "name_lower": "health", "amount": "2,050", "pct": 33},
        {"name": "Transport", "name_lower": "transport", "amount": "1,800", "pct": 28},
        {"name": "Entertainment", "name_lower": "entertainment", "amount": "1,200", "pct": 18},
        {"name": "Shopping", "name_lower": "shopping", "amount": "2,800", "pct": 42},
        {"name": "Other", "name_lower": "other", "amount": "950", "pct": 15},
    ]

    member_since = "November 2026"

    return render_template("profile.html",
                           transactions=transactions,
                           categories=categories,
                           member_since=member_since)


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
