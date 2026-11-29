"""Query helpers for Spendly — pure database queries (no Flask imports)."""

from database.db import get_db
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


def get_summary_stats(user_id):
    """Return dict with total_spent, transaction_count, top_category for a user."""
    conn = get_db()
    try:
        # Get total spent and transaction count
        stats = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as total_spent, COUNT(*) as transaction_count "
            "FROM expenses WHERE user_id = ?",
            (user_id,)
        ).fetchone()

        total_spent = stats["total_spent"] or 0
        transaction_count = stats["transaction_count"] or 0

        # Get top category (highest total amount)
        top_category_row = conn.execute(
            "SELECT category, SUM(amount) as cat_total "
            "FROM expenses WHERE user_id = ? "
            "GROUP BY category ORDER BY cat_total DESC LIMIT 1",
            (user_id,)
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


def get_recent_transactions(user_id, limit=10):
    """Return list of dicts with date, description, category, amount for a user."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT date, description, category, amount "
            "FROM expenses WHERE user_id = ? "
            "ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()

        transactions = []
        for row in rows:
            transactions.append({
                "date": row["date"],
                "description": row["description"] or "",
                "category": row["category"],
                "category_lower": row["category"].lower(),
                "amount": f"{row['amount']:,.2f}".replace(",", ",")
            })
        return transactions
    finally:
        conn.close()


def get_category_breakdown(user_id):
    """Return list of dicts with name, amount, pct for each category (pct sums to 100)."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category as name, SUM(amount) as amount "
            "FROM expenses WHERE user_id = ? "
            "GROUP BY category ORDER BY amount DESC",
            (user_id,)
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