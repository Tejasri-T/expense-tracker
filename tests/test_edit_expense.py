"""Tests for Step 8: Edit Expense feature."""

import pytest
import tempfile
import os

# We'll import the app inside the fixture after patching DB_PATH


# ------------------------------------------------------------------ #
# Fixtures                                                           #
# ------------------------------------------------------------------ #

@pytest.fixture
def app():
    """Flask app with temporary SQLite database for testing."""
    import database.db as db_module
    from app import app as flask_app
    from pathlib import Path
    import tempfile

    # Create a temp database file
    db_fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(db_fd)

    flask_app.config.update({
        'TESTING': True,
        'SECRET_KEY': 'test-secret',
        'WTF_CSRF_ENABLED': False,
    })

    # Override DB_PATH to use temp file for tests
    original_db_path = db_module.DB_PATH
    db_module.DB_PATH = Path(db_path)

    with flask_app.app_context():
        # Re-initialize tables with temp DB
        db_module.init_db()
        yield flask_app

    # Cleanup
    db_module.DB_PATH = original_db_path
    try:
        os.unlink(db_path)
    except OSError:
        pass


@pytest.fixture
def client(app):
    """Test client for making requests."""
    return app.test_client()


@pytest.fixture
def auth_client(client):
    """Test client with a logged-in user."""
    # Register and log in a test user
    client.post('/register', data={
        'name': 'Test User',
        'email': 'test@example.com',
        'password': 'testpass123'
    })
    client.post('/login', data={
        'email': 'test@example.com',
        'password': 'testpass123'
    })
    return client


@pytest.fixture
def two_users(client, app):
    """Create two users with expenses for ownership testing."""
    from database.db import get_db
    from werkzeug.security import generate_password_hash

    password_hash = generate_password_hash("testpass123")

    with app.app_context():
        conn = get_db()
        # User 1
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("User One", "user1@example.com", password_hash)
        )
        user1_id = cursor.lastrowid
        # User 1 expense
        cursor = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (user1_id, 100.0, "Food", "2026-03-20", "Lunch")
        )
        expense1_id = cursor.lastrowid
        # User 2
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("User Two", "user2@example.com", password_hash)
        )
        user2_id = cursor.lastrowid
        # User 2 expense
        cursor = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (user2_id, 200.0, "Transport", "2026-03-21", "Bus fare")
        )
        expense2_id = cursor.lastrowid
        conn.commit()
        conn.close()

    # Log in as user1
    client.post('/login', data={
        'email': 'user1@example.com',
        'password': 'testpass123'
    })
    return client, user1_id, user2_id, expense1_id, expense2_id


# ------------------------------------------------------------------ #
# Unit tests for get_expense_by_id and update_expense               #
# ------------------------------------------------------------------ #

class TestGetExpenseById:
    """Unit tests for the get_expense_by_id query helper."""

    def test_get_expense_by_id_valid_owner(self, app):
        """Valid expense_id with correct user_id returns the row."""
        from database.queries import get_expense_by_id
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Test User", "test@example.com", "hashed_password")
            )
            user_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

            expense = get_expense_by_id(expense_id, user_id)

            assert expense is not None
            assert expense["id"] == expense_id
            assert expense["user_id"] == user_id
            assert expense["amount"] == 50.0
            assert expense["category"] == "Food"
            assert expense["date"] == "2026-03-20"
            assert expense["description"] == "Lunch"

    def test_get_expense_by_id_wrong_user(self, app):
        """Valid expense_id with wrong user_id returns None."""
        from database.queries import get_expense_by_id
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("User One", "user1@example.com", "hashed_password")
            )
            user1_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("User Two", "user2@example.com", "hashed_password")
            )
            user2_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user1_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

            expense = get_expense_by_id(expense_id, user2_id)

            assert expense is None

    def test_get_expense_by_id_nonexistent(self, app):
        """Non-existent expense_id returns None."""
        from database.queries import get_expense_by_id
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Test User", "test@example.com", "hashed_password")
            )
            user_id = cursor.lastrowid
            conn.commit()
            conn.close()

            expense = get_expense_by_id(99999, user_id)

            assert expense is None


class TestUpdateExpense:
    """Unit tests for the update_expense query helper."""

    def test_update_expense_valid_owner(self, app):
        """Valid expense_id with correct user_id updates the row."""
        from database.queries import update_expense, get_expense_by_id
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Test User", "test@example.com", "hashed_password")
            )
            user_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

            rows_affected = update_expense(expense_id, user_id, 99.0, "Transport", "2026-03-21", "Bus fare")

            assert rows_affected == 1

            # Verify update
            expense = get_expense_by_id(expense_id, user_id)
            assert expense["amount"] == 99.0
            assert expense["category"] == "Transport"
            assert expense["date"] == "2026-03-21"
            assert expense["description"] == "Bus fare"

    def test_update_expense_wrong_user(self, app):
        """Valid expense_id with wrong user_id affects 0 rows, no error."""
        from database.queries import update_expense, get_expense_by_id
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("User One", "user1@example.com", "hashed_password")
            )
            user1_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("User Two", "user2@example.com", "hashed_password")
            )
            user2_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user1_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

            rows_affected = update_expense(expense_id, user2_id, 99.0, "Transport", "2026-03-21", "Bus fare")

            assert rows_affected == 0

            # Verify original expense unchanged
            expense = get_expense_by_id(expense_id, user1_id)
            assert expense["amount"] == 50.0
            assert expense["category"] == "Food"


# ------------------------------------------------------------------ #
# Route tests for /expenses/<id>/edit                               #
# ------------------------------------------------------------------ #

class TestEditExpenseRoutes:
    """Route tests for GET and POST /expenses/<id>/edit."""

    # --- GET /expenses/<id>/edit ---

    def test_get_edit_expense_unauthenticated_redirects_to_login(self, client, app):
        """Unauthenticated GET redirects to /login (302)."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Test User", "test@example.com", "hashed_password")
            )
            user_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = client.get(f'/expenses/{expense_id}/edit')
        assert response.status_code == 302
        assert '/login' in response.location

    def test_get_edit_expense_authenticated_own_returns_200(self, auth_client, app):
        """Authenticated GET for own expense returns 200 with pre-filled form."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.get(f'/expenses/{expense_id}/edit')
        assert response.status_code == 200

        # Check form pre-filled with expense values
        assert b'50.0' in response.data or b'50' in response.data
        assert b'Food' in response.data
        assert b'2026-03-20' in response.data
        assert b'Lunch' in response.data

        # Check category dropdown has Food pre-selected
        assert b'<option value="Food" selected>Food</option>' in response.data

    def test_get_edit_expense_authenticated_other_user_returns_404(self, two_users):
        """Authenticated GET for other user's expense returns 404."""
        client, user1_id, user2_id, expense1_id, expense2_id = two_users

        # Try to access user2's expense while logged in as user1
        response = client.get(f'/expenses/{expense2_id}/edit')
        assert response.status_code == 404

    def test_get_edit_expense_authenticated_nonexistent_returns_404(self, auth_client):
        """Authenticated GET for non-existent expense returns 404."""
        response = auth_client.get('/expenses/99999/edit')
        assert response.status_code == 404

    # --- POST /expenses/<id>/edit ---

    def test_post_edit_expense_unauthenticated_redirects_to_login(self, client, app):
        """Unauthenticated POST redirects to /login (302)."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Test User", "test@example.com", "hashed_password")
            )
            user_id = cursor.lastrowid
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = client.post(f'/expenses/{expense_id}/edit', data={
            'amount': '75.0',
            'category': 'Food',
            'date': '2026-03-21',
            'description': 'Dinner'
        })
        assert response.status_code == 302
        assert '/login' in response.location

    def test_post_edit_expense_valid_data_redirects_to_profile_and_updates(self, auth_client, app):
        """Valid POST redirects to /profile (302) and updates DB."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.post(f'/expenses/{expense_id}/edit', data={
            'amount': '75.0',
            'category': 'Transport',
            'date': '2026-03-21',
            'description': 'Bus fare'
        })
        assert response.status_code == 302
        assert '/profile' in response.location

        # Verify update in database
        with app.app_context():
            conn = get_db()
            expense = conn.execute(
                "SELECT * FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
            conn.close()

            assert expense is not None
            assert expense["amount"] == 75.0
            assert expense["category"] == "Transport"
            assert expense["date"] == "2026-03-21"
            assert expense["description"] == "Bus fare"

    def test_post_edit_expense_other_user_returns_404(self, two_users):
        """POST for other user's expense returns 404."""
        client, user1_id, user2_id, expense1_id, expense2_id = two_users

        response = client.post(f'/expenses/{expense2_id}/edit', data={
            'amount': '75.0',
            'category': 'Transport',
            'date': '2026-03-21',
            'description': 'Bus fare'
        })
        assert response.status_code == 404

    def test_post_edit_expense_missing_amount_returns_200_with_error(self, auth_client, app):
        """Missing amount returns 200 with error message."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.post(f'/expenses/{expense_id}/edit', data={
            'amount': '',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'amount' in response.data.lower() or b'required' in response.data.lower()

    def test_post_edit_expense_amount_zero_returns_200_with_error(self, auth_client, app):
        """Amount = 0 returns 200 with error message."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.post(f'/expenses/{expense_id}/edit', data={
            'amount': '0',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'greater than 0' in response.data.lower() or b'must be greater than 0' in response.data.lower()

    def test_post_edit_expense_non_numeric_amount_returns_200_with_error(self, auth_client, app):
        """Non-numeric amount returns 200 with error message."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.post(f'/expenses/{expense_id}/edit', data={
            'amount': 'abc',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'valid number' in response.data.lower() or b'number' in response.data.lower()

    def test_post_edit_expense_invalid_category_returns_200_with_error(self, auth_client, app):
        """Invalid category returns 200 with error message."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.post(f'/expenses/{expense_id}/edit', data={
            'amount': '50.0',
            'category': 'InvalidCategory',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'invalid category' in response.data.lower() or b'category' in response.data.lower()

    def test_post_edit_expense_invalid_date_returns_200_with_error(self, auth_client, app):
        """Invalid date string returns 200 with error message."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.post(f'/expenses/{expense_id}/edit', data={
            'amount': '50.0',
            'category': 'Food',
            'date': 'not-a-date',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'date' in response.data.lower() or b'invalid' in response.data.lower()

    def test_post_edit_expense_no_description_redirects_to_profile_and_stores_null(self, auth_client, app):
        """No description (optional) redirects to /profile and stores description as NULL."""
        from database.db import get_db

        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]
            cursor = conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                (user_id, 50.0, "Food", "2026-03-20", "Lunch")
            )
            expense_id = cursor.lastrowid
            conn.commit()
            conn.close()

        response = auth_client.post(f'/expenses/{expense_id}/edit', data={
            'amount': '50.0',
            'category': 'Food',
            'date': '2026-03-20',
            'description': ''  # empty string for optional field
        })
        assert response.status_code == 302
        assert '/profile' in response.location

        # Verify row updated with description = NULL
        with app.app_context():
            conn = get_db()
            expense = conn.execute(
                "SELECT description FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
            conn.close()

            assert expense is not None
            assert expense["description"] is None, "Empty description should be stored as NULL"