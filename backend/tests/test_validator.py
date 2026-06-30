import pytest
from backend.services.validator import validate_record

def test_validate_record_valid():
    record = {
        "full_name": "John Doe",
        "email": "john@example.com",
        "phone": "+919876543210",
        "urls": "https://linkedin.com/in/johndoe",
        "education": "B.Tech (2020)"
    }
    is_valid, errors, warnings = validate_record(record)
    assert is_valid is True
    assert len(errors) == 0

def test_validate_record_missing_name_email():
    record = {
        "phone": "+919876543210"
    }
    is_valid, errors, warnings = validate_record(record)
    assert is_valid is False
    assert any("name is missing" in err for err in errors)
    assert any("email is missing" in err for err in errors)

def test_validate_record_invalid_email():
    record = {
        "full_name": "John Doe",
        "email": "john_at_example_dot_com"
    }
    is_valid, errors, warnings = validate_record(record)
    assert is_valid is False
    assert any("Invalid email format" in err for err in errors)

def test_validate_record_future_year():
    record = {
        "full_name": "John Doe",
        "email": "john@example.com",
        "education": "B.Tech in CS (2045)"
    }
    is_valid, errors, warnings = validate_record(record)
    assert is_valid is True  # Future graduation year is a warning, not a blocking error
    assert any("graduation year 2045 is set in the far future" in warn.lower() for warn in warnings)
