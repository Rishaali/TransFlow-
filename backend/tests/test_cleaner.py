import pytest
from backend.services.cleaner import (
    clean_string, clean_email, clean_phone, clean_urls, 
    clean_skills, parse_education_string, parse_experience_string,
    clean_languages, clean_certifications, clean_record
)

def test_clean_string():
    cleaned, ops = clean_string("  John    Doe  ")
    assert cleaned == "John Doe"
    assert "Removed duplicate spaces" in ops[0]

    cleaned, ops = clean_string(None)
    assert cleaned is None
    assert "Converted null-like" in ops[0]

def test_clean_email():
    cleaned, ops = clean_email("  JOHN@GMAIL.COM  ")
    assert cleaned == "john@gmail.com"
    assert any("lowercase" in op for op in ops)

def test_clean_phone():
    # Inferred +91
    cleaned, ops = clean_phone("98765 43210")
    assert cleaned == "+919876543210"
    assert any("Inferred +91" in op for op in ops)

    # Inferred +1
    cleaned, ops = clean_phone("234 567 8901")
    assert cleaned == "+12345678901"
    assert any("Inferred +1" in op for op in ops)

    # Already has plus
    cleaned, ops = clean_phone("+44 7911 123456")
    assert cleaned == "+447911123456"

def test_clean_urls():
    urls, ops = clean_urls("google.com, github.com")
    assert "https://google.com" in urls
    assert "https://github.com" in urls
    assert any("Inferred 'https://'" in op for op in ops)

def test_clean_skills():
    skills, ops = clean_skills("python, react, ts, fastApi; python")
    assert skills == ["FastAPI", "Python", "React", "TypeScript"]
    assert any("Removed duplicate skills" in op for op in ops)
    assert any("Sorted skills alphabetically" in op for op in ops)

def test_parse_education_string():
    edu, ops = parse_education_string("B.Tech in CS from IIT Bombay (2020)")
    assert len(edu) == 1
    assert edu[0]["degree"] == "Bachelor of Technology"
    assert edu[0]["institution"] == "Iit Bombay"
    assert edu[0]["graduation_year"] == 2020

def test_parse_experience_string():
    exp, ops = parse_experience_string("Software Engineer at Google (2020 - Present)")
    assert len(exp) == 1
    assert exp[0]["job_title"] == "Software Engineer"
    assert exp[0]["company"] == "Google"
    assert exp[0]["start_date"] == "2020"
    assert exp[0]["end_date"] == "Present"
