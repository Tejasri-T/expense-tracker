import sys
import os

# Add the project root to the path
sys.path.insert(0, r'D:\claude\expense-tracker')

# Run pytest
import pytest
sys.exit(pytest.main(["-v", "tests/test_add_expense.py"]))