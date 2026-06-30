import pytest
from backend.services.transformer import (
    normalize_degree, normalize_company, normalize_job_title,
    merge_education, merge_experience, transform_record
)

def test_normalize_degree():
    deg, ops = normalize_degree("b.tech")
    assert deg == "Bachelor of Technology"
    assert len(ops) > 0

    deg, ops = normalize_degree("M.Sc")
    assert deg == "Master of Science"

def test_normalize_company():
    comp, ops = normalize_company("Google Inc.")
    assert comp == "Google"
    assert len(ops) > 0

    comp, ops = normalize_company("Microsoft Corporation")
    assert comp == "Microsoft"

def test_normalize_job_title():
    title, ops = normalize_job_title("sde 2")
    assert title == "Software Engineer"
    assert len(ops) > 0

    title, ops = normalize_job_title("senior developer")
    assert title == "Senior Software Engineer"

def test_merge_education():
    edu_list = [
        {"degree": "btech", "institution": "IIT Bombay", "graduation_year": None},
        {"degree": "B.Tech", "institution": "IIT Bombay", "graduation_year": 2020}
    ]
    merged, ops = merge_education(edu_list)
    assert len(merged) == 1
    assert merged[0]["degree"] == "Bachelor of Technology"
    assert merged[0]["graduation_year"] == 2020

def test_merge_experience():
    exp_list = [
        {"job_title": "sde", "company": "Google LLC", "start_date": "2020", "end_date": "2022"},
        {"job_title": "Software Engineer", "company": "Google", "start_date": None, "end_date": None}
    ]
    merged, ops = merge_experience(exp_list)
    assert len(merged) == 1
    assert merged[0]["job_title"] == "Software Engineer"
    assert merged[0]["company"] == "Google"
    assert merged[0]["start_date"] == "2020"
