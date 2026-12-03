#!/usr/bin/env python
"""Script to run pytest."""
import pytest

if __name__ == "__main__":
    pytest.main(["-v", "tests/test_add_expense.py"])