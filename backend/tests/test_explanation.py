import pytest
from backend.services.explanation import generate_explanations

def test_generate_explanations():
    original_row = {
        "Name": "John    Doe",
        "email_id": "JOHN@GMAIL.COM",
        "phone": "98765 43210"
    }
    
    cleaned_profile = {
        "full_name": "John Doe",
        "email": "john@gmail.com",
        "phone": "+919876543210"
    }
    
    operations = {
        "full_name": ["Removed duplicate spaces and trimmed whitespace"],
        "email": ["Converted email address to lowercase"],
        "phone": ["Inferred +91 (India) country code for 10-digit mobile number", "Removed non-numeric characters"]
    }
    
    confidence_breakdown = {
        "full_name": 98.0,
        "email": 100.0,
        "phone": 80.0
    }
    
    confidence_explanations = {
        "full_name": "Extra spaces were removed during normalization.",
        "email": "Matched deterministic normalization rules.",
        "phone": "Country code was inferred."
    }
    
    explanations = generate_explanations(
        original_row,
        cleaned_profile,
        operations,
        confidence_breakdown,
        confidence_explanations,
        []
    )
    
    assert "full_name" in explanations
    assert explanations["full_name"].original_value == "Name: John    Doe"
    assert explanations["full_name"].normalized_value == "John Doe"
    assert explanations["full_name"].confidence == 98.0
    assert explanations["full_name"].validation_status == "CORRECTED"
    assert "Converted email address to lowercase" in explanations["email"].operations_applied
    assert explanations["phone"].confidence == 80.0
    assert explanations["phone"].validation_status == "INFERRED"
