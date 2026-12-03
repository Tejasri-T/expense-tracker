"""Tests for Step 7: Add Expense feature."""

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


# ------------------------------------------------------------------ #
# Unit tests for insert_expense                                      #
# ------------------------------------------------------------------ #

class TestInsertExpense:
    """Unit tests for the insert_expense query helper."""

    def test_insert_expense_valid_data(self, app):
        """Valid data inserts a row that can be queried back."""
        from database.queries import insert_expense
        from database.db import get_db

        with app.app_context():
            # Create a user first
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Test User", "test@example.com", "hashed_password")
            )
            user_id = cursor.lastrowid
            conn.commit()
            conn.close()

            # Insert expense
            expense_id = insert_expense(
                user_id=user_id,
                amount=50.0,
                category="Food",
                date="2026-03-20",
                description="Lunch"
            )

            assert expense_id is not None, "insert_expense should return the new row ID"

            # Query back and verify
            conn = get_db()
            row = conn.execute(
                "SELECT * FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
            conn.close()

            assert row is not None, "Expense row should exist in database"
            assert row["user_id"] == user_id
            assert row["amount"] == 50.0
            assert row["category"] == "Food"
            assert row["date"] == "2026-03-20"
            assert row["description"] == "Lunch"

    def test_insert_expense_description_none_stores_as_null(self, app):
        """description=None stores as NULL in the database."""
        from database.queries import insert_expense
        from database.db import get_db

        with app.app_context():
            # Create a user first
            conn = get_db()
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Test User", "test2@example.com", "hashed_password")
            )
            user_id = cursor.lastrowid
            conn.commit()
            conn.close()

            # Insert expense with description=None
            expense_id = insert_expense(
                user_id=user_id,
                amount=25.0,
                category="Transport",
                date="2026-03-21",
                description=None
            )

            # Query back and verify description is NULL
            conn = get_db()
            row = conn.execute(
                "SELECT description FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
            conn.close()

            assert row is not None
            assert row["description"] is None, "Description should be stored as NULL"


# ------------------------------------------------------------------ #
# Route tests for /expenses/add                                      #
# ------------------------------------------------------------------ #

class TestAddExpenseRoutes:
    """Route tests for GET and POST /expenses/add."""

    # --- GET /expenses/add ---

    def test_get_add_expense_unauthenticated_redirects_to_login(self, client):
        """Unauthenticated GET redirects to /login (302)."""
        response = client.get('/expenses/add')
        assert response.status_code == 302
        assert '/login' in response.location

    def test_get_add_expense_authenticated_returns_200(self, auth_client):
        """Authenticated GET returns 200."""
        response = auth_client.get('/expenses/add')
        assert response.status_code == 200

    def test_get_add_expense_authenticated_contains_category_select_with_7_options(self, auth_client):
        """Authenticated GET response contains <select> with all 7 category options."""
        from database.db import CATEGORIES

        response = auth_client.get('/expenses/add')
        assert response.status_code == 200

        # Check for all 7 categories in the response
        for category in CATEGORIES:
            assert category.encode() in response.data, f"Category '{category}' not found in response"

        # Check there are exactly 7 option elements (plus the disabled placeholder)
        option_count = response.data.count(b'<option value="')
        assert option_count == 8, f"Expected 8 option elements (7 categories + placeholder), found {option_count}"

    def test_get_add_expense_authenticated_contains_form_with_method_post(self, auth_client):
        """Authenticated GET response contains <form method=\"POST\">."""
        response = auth_client.get('/expenses/add')
        assert response.status_code == 200
        assert b'form' in response.data
        assert b'method="POST"' in response.data or b"method='POST'" in response.data

    # --- POST /expenses/add ---

    def test_post_add_expense_unauthenticated_redirects_to_login(self, client):
        """Unauthenticated POST redirects to /login (302)."""
        response = client.post('/expenses/add', data={
            'amount': '50.0',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 302
        assert '/login' in response.location

    def test_post_add_expense_valid_data_redirects_to_profile_and_inserts_row(self, auth_client, app):
        """Valid POST redirects to /profile (302) and inserts row in DB."""
        from database.db import get_db

        response = auth_client.post('/expenses/add', data={
            'amount': '50.0',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 302
        assert '/profile' in response.location

        # Verify row exists in database for test user
        with app.app_context():
            conn = get_db()
            # Get the test user's ID
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]

            expense = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                (user_id,)
            ).fetchone()
            conn.close()

            assert expense is not None, "Expense should be inserted for the test user"
            assert expense["amount"] == 50.0
            assert expense["category"] == "Food"
            assert expense["date"] == "2026-03-20"
            assert expense["description"] == "Lunch"

    def test_post_add_expense_missing_amount_returns_200_with_error(self, auth_client):
        """Missing amount returns 200 with error message."""
        response = auth_client.post('/expenses/add', data={
            'amount': '',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'amount' in response.data.lower() or b'required' in response.data.lower()

    def test_post_add_expense_amount_zero_returns_200_with_error(self, auth_client):
        """Amount = 0 returns 200 with error message."""
        response = auth_client.post('/expenses/add', data={
            'amount': '0',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'greater than 0' in response.data.lower() or b'must be greater than 0' in response.data.lower()

    def test_post_add_expense_non_numeric_amount_returns_200_with_error(self, auth_client):
        """Non-numeric amount returns 200 with error message."""
        response = auth_client.post('/expenses/add', data={
            'amount': 'abc',
            'category': 'Food',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'valid number' in response.data.lower() or b'number' in response.data.lower()

    def test_post_add_expense_invalid_category_returns_200_with_error(self, auth_client):
        """Invalid category returns 200 with error message."""
        response = auth_client.post('/expenses/add', data={
            'amount': '50.0',
            'category': 'InvalidCategory',
            'date': '2026-03-20',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'invalid category' in response.data.lower() or b'category' in response.data.lower()

    def test_post_add_expense_invalid_date_returns_200_with_error(self, auth_client):
        """Invalid date string returns 200 with error message."""
        response = auth_client.post('/expenses/add', data={
            'amount': '50.0',
            'category': 'Food',
            'date': 'not-a-date',
            'description': 'Lunch'
        })
        assert response.status_code == 200
        assert b'date' in response.data.lower() or b'invalid' in response.data.lower()

    def test_post_add_expense_no_description_redirects_to_profile_and_stores_null(self, auth_client, app):
        """No description (optional) redirects to /profile and stores description as NULL."""
        from database.db import get_db

        response = auth_client.post('/expenses/add', data={
            'amount': '50.0',
            'category': 'Food',
            'date': '2026-03-20',
            'description': ''  # empty string for optional field
        })
        assert response.status_code == 302
        assert '/profile' in response.location

        # Verify row exists with description = NULL
        with app.app_context():
            conn = get_db()
            user = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("test@example.com",)
            ).fetchone()
            user_id = user["id"]

            expense = conn.execute(
                "SELECT description FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                (user_id,)
            ).fetchone()
            conn.close()

            assert expense is not None
            assert expense["description"] is None, "Empty description should be stored as NULL"