"""Query helpers for Spendly — pure database queries (no Flask imports)."""

from database.db import get_db, CATEGORIES
from datetime import datetime


def get_user_by_id(user_id):
    """Return dict with name, email, member_since for a user, or None if not found."""
    conn = get_db()
    try:
        user = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        if not user:
            return None
        # Format member_since as "Month YYYY"
        created_at = user["created_at"]
        if created_at:
            dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            member_since = dt.strftime("%B %Y")
        else:
            member_since = "Unknown"
        return {
            "name": user["name"],
            "email": user["email"],
            "member_since": member_since
        }
    finally:
        conn.close()


def _build_date_filter(start_date, end_date):
    """Build WHERE clause and params for date filtering."""
    where_parts = []
    params = []
    if start_date:
        where_parts.append("date >= ?")
        params.append(start_date)
    if end_date:
        where_parts.append("date <= ?")
        params.append(end_date)
    where_clause = " AND ".join(where_parts) if where_parts else None
    return where_clause, params


def get_summary_stats(user_id, start_date=None, end_date=None):
    """Return dict with total_spent, transaction_count, top_category for a user."""
    conn = get_db()
    try:
        # Build date filter
        where_clause, date_params = _build_date_filter(start_date, end_date)
        user_params = [user_id]
        if where_clause:
            user_params.extend(date_params)

        # Get total spent and transaction count
        base_query = "FROM expenses WHERE user_id = ?"
        if where_clause:
            base_query += f" AND {where_clause}"

        stats = conn.execute(
            f"SELECT COALESCE(SUM(amount), 0) as total_spent, COUNT(*) as transaction_count {base_query}",
            tuple(user_params)
        ).fetchone()

        total_spent = stats["total_spent"] or 0
        transaction_count = stats["transaction_count"] or 0

        # Get top category (highest total amount)
        top_category_row = conn.execute(
            f"SELECT category, SUM(amount) as cat_total {base_query} GROUP BY category ORDER BY cat_total DESC LIMIT 1",
            tuple(user_params)
        ).fetchone()

        if top_category_row:
            top_category = top_category_row["category"]
        else:
            top_category = "N/A"

        return {
            "total_spent": total_spent,
            "transaction_count": transaction_count,
            "top_category": top_category
        }
    finally:
        conn.close()


def get_recent_transactions(user_id, limit=10, start_date=None, end_date=None):
    """Return list of dicts with id, date, description, category, amount for a user."""
    conn = get_db()
    try:
        # Build date filter
        where_clause, date_params = _build_date_filter(start_date, end_date)
        user_params = [user_id]
        if where_clause:
            user_params.extend(date_params)

        base_query = "FROM expenses WHERE user_id = ?"
        if where_clause:
            base_query += f" AND {where_clause}"

        rows = conn.execute(
            f"SELECT id, date, description, category, amount {base_query} ORDER BY date DESC, id DESC LIMIT ?",
            tuple(user_params + [limit])
        ).fetchall()

        transactions = []
        for row in rows:
            transactions.append({
                "id": row["id"],
                "date": row["date"],
                "description": row["description"] or "",
                "category": row["category"],
                "category_lower": row["category"].lower(),
                "amount": f"{row['amount']:,.2f}".replace(",", ",")
            })
        return transactions
    finally:
        conn.close()


def get_category_breakdown(user_id, start_date=None, end_date=None):
    """Return list of dicts with name, amount, pct for each category (pct sums to 100)."""
    conn = get_db()
    try:
        # Build date filter
        where_clause, date_params = _build_date_filter(start_date, end_date)
        user_params = [user_id]
        if where_clause:
            user_params.extend(date_params)

        base_query = "FROM expenses WHERE user_id = ?"
        if where_clause:
            base_query += f" AND {where_clause}"

        rows = conn.execute(
            f"SELECT category as name, SUM(amount) as amount {base_query} GROUP BY category ORDER BY amount DESC",
            tuple(user_params)
        ).fetchall()

        if not rows:
            return []

        # Calculate total
        total = sum(row["amount"] for row in rows)

        # Calculate percentages (rounded to nearest int)
        breakdown = []
        for row in rows:
            pct = round((row["amount"] / total) * 100) if total > 0 else 0
            breakdown.append({
                "name": row["name"],
                "name_lower": row["name"].lower(),
                "amount": f"{row['amount']:,.2f}".replace(",", ","),
                "pct": pct
            })

        # Adjust largest category to absorb rounding remainder so sum = 100
        pct_sum = sum(cat["pct"] for cat in breakdown)
        if pct_sum != 100 and breakdown:
            diff = 100 - pct_sum
            breakdown[0]["pct"] += diff

        return breakdown
    finally:
        conn.close()


def get_expense_by_id(expense_id, user_id):
    """Return a single expense dict if it belongs to the given user, else None."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, user_id, amount, category, date, description FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id)
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "user_id": row["user_id"],
            "amount": row["amount"],
            "category": row["category"],
            "date": row["date"],
            "description": row["description"]
        }
    finally:
        conn.close()


def update_expense(expense_id, user_id, amount, category, date, description=None):
    """Update an expense row scoped to user_id for ownership safety. Returns rows affected."""
    if category not in CATEGORIES:
        raise ValueError(f"Invalid category: {category}")

    if isinstance(description, str):
        description = description.strip() or None

    conn = get_db()
    try:
        cursor = conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? WHERE id = ? AND user_id = ?",
            (float(amount), category, date, description, expense_id, user_id)
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def insert_expense(user_id, amount, category, date, description=None):
    """Insert a new expense row into the expenses table and return its id."""
    if category not in CATEGORIES:
        raise ValueError(f"Invalid category: {category}")

    if isinstance(description, str):
        description = description.strip() or None

    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (user_id, float(amount), category, date, description),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def delete_expense(expense_id, user_id):
    """Delete an expense row scoped to user_id for ownership safety. Returns rows affected."""
    conn = get_db()
    try:
        cursor = conn.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id)
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()