import pytest
from backend.services.parser import (
    detect_delimiter_and_encoding, map_headers, parse_csv_to_generator
)

def test_detect_delimiter_and_encoding():
    csv_data = b"name,email,phone\nJohn Doe,john@example.com,12345"
    delim, enc = detect_delimiter_and_encoding(csv_data)
    assert delim == ","
    assert enc == "utf-8"

    csv_data_semicolon = b"name;email;phone\nJohn Doe;john@example.com;12345"
    delim, enc = detect_delimiter_and_encoding(csv_data_semicolon)
    assert delim == ";"

def test_map_headers():
    headers = ["Email ID", "Full Name", "Contact No", "Skills/Technologies"]
    mapping = map_headers(headers)
    assert mapping["email"] == "Email ID"
    assert mapping["full_name"] == "Full Name"
    assert mapping["phone"] == "Contact No"
    assert mapping["skills"] == "Skills/Technologies"

def test_parse_csv_to_generator():
    csv_data = b"name,email,skills\nJohn Doe,john@gmail.com,Python;React\nJane Smith,jane@gmail.com,Java"
    records = list(parse_csv_to_generator(csv_data))
    assert len(records) == 2
    assert records[0]["full_name"] == "John Doe"
    assert records[0]["email"] == "john@gmail.com"
    assert records[0]["skills"] == "Python;React"
    assert records[1]["full_name"] == "Jane Smith"
