import re
import logging
from datetime import datetime
from typing import Dict, Any, List, Tuple

logger = logging.getLogger("app.services.validator")

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,6}$")
# Allow spaces, dashes, parentheses, plus sign and dots in phone numbers
PHONE_REGEX = re.compile(r"^\+?[\d\s\-\(\)\.]{5,20}$")
# Simple URL regex that checks for domain and basic structure
URL_REGEX = re.compile(
    r"^(https?:\/\/)?(www\.)?([a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,6}(\/[a-zA-Z0-9\-\._\?\,\'\/\\\+&%\$#\=~]*)?$"
)

def validate_record(record: Dict[str, Any]) -> Tuple[bool, List[str], List[str]]:
    """
    Validates a raw record after parsing.
    Returns:
        is_valid (bool): True if the record meets minimum requirements to be processed.
        errors (list): List of critical errors that might reject the record.
        warnings (list): List of minor warnings that can be cleaned/corrected.
    """
    errors = []
    warnings = []
    
    # Check Required Fields: Full Name (or First/Last Name) and Email are crucial.
    full_name = record.get("full_name")
    first_name = record.get("first_name")
    last_name = record.get("last_name")
    email = record.get("email")
    
    has_name = (
        (full_name is not None and str(full_name).strip() != "") or
        (first_name is not None and str(first_name).strip() != "") or
        (last_name is not None and str(last_name).strip() != "")
    )
    
    if not has_name:
        errors.append("Candidate name is missing (full_name or first_name/last_name required).")
        
    if not email or str(email).strip() == "":
        errors.append("Candidate email is missing.")
    else:
        email_str = str(email).strip()
        if not EMAIL_REGEX.match(email_str):
            # If email is totally invalid, reject the candidate
            errors.append(f"Invalid email format: '{email_str}'")

    # Validate Phone
    phone = record.get("phone")
    if phone and str(phone).strip() != "":
        phone_str = str(phone).strip()
        # Clean common nulls
        if phone_str.lower() not in ["null", "none", "nan", "n/a"]:
            if not PHONE_REGEX.match(phone_str):
                warnings.append(f"Inconsistent/malformed phone format: '{phone_str}'")

    # Validate URLs (if present as list or string)
    urls = record.get("urls")
    if urls:
        url_list = []
        if isinstance(urls, str):
            # Split by common delimiters like comma, semicolon, or space
            url_list = [u.strip() for u in re.split(r"[\s,;]+", urls) if u.strip()]
        elif isinstance(urls, list):
            url_list = [str(u).strip() for u in urls if u]
            
        for u in url_list:
            if u.lower() not in ["null", "none", "nan", "n/a"] and not URL_REGEX.match(u):
                warnings.append(f"Invalid URL structure detected: '{u}'")

    # Validate Education graduation year if present
    edu = record.get("education")
    if edu and isinstance(edu, str):
        # Check if contains a 4 digit year
        years = re.findall(r"\b(19\d{2}|20\d{2})\b", edu)
        for yr in years:
            year_val = int(yr)
            current_year = datetime.now().year
            if year_val > current_year + 6:
                warnings.append(f"Graduation year {year_val} is set in the far future.")

    # Validate Experience/Dates
    exp = record.get("experience")
    if exp and isinstance(exp, str):
        # Basic scan for suspicious dates
        years = re.findall(r"\b(19\d{2}|20\d{2})\b", exp)
        for yr in years:
            year_val = int(yr)
            if year_val > datetime.now().year + 1:
                warnings.append(f"Work experience year {year_val} is in the future.")

    # Determine if record is valid
    is_valid = len(errors) == 0
    return is_valid, errors, warnings
