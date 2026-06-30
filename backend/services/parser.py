import pandas as pd
import io
import csv
import logging
from typing import List, Dict, Any, Generator, Tuple

logger = logging.getLogger("app.services.parser")

COLUMN_ALIASES = {
    "email": ["email", "email_id", "email_address", "mail", "email address", "emailid"],
    "full_name": ["name", "full_name", "fullname", "candidate_name", "candidate name", "candidate"],
    "first_name": ["first_name", "firstname", "first name", "fname"],
    "last_name": ["last_name", "lastname", "last name", "lname"],
    "phone": ["phone", "phone_number", "phonenumber", "mobile", "contact", "contact_number", "telephone", "phone_no"],
    "location": ["location", "city", "address", "country", "state", "loc"],
    "urls": ["urls", "url", "links", "link", "linkedin", "linkedin_url", "github", "github_url", "portfolio", "website"],
    "skills": ["skills", "skill", "tech", "technology", "technologies", "key_skills", "key skills", "languages_known_tech", "skills/technologies"],
    "education": ["education", "degree", "school", "university", "college", "graduation", "grad_year", "graduation_year", "study"],
    "experience": ["experience", "company", "job_title", "job title", "title", "work_history", "history", "employer"],
    "languages": ["languages", "language", "lang", "spoken_languages"],
    "certifications": ["certifications", "certification", "certs", "cert", "credentials"]
}

def detect_delimiter_and_encoding(content_bytes: bytes) -> Tuple[str, str]:
    """
    Detects delimiter and encoding of the input CSV bytes.
    """
    if not content_bytes or len(content_bytes.strip()) == 0:
        raise ValueError("The input CSV file is empty.")

    # Try different encodings
    encodings = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]
    detected_encoding = "utf-8"
    decoded_content = ""
    
    for enc in encodings:
        try:
            decoded_content = content_bytes.decode(enc)
            detected_encoding = enc
            break
        except UnicodeDecodeError:
            continue
    else:
        # Fallback if none decode completely without errors
        detected_encoding = "utf-8"
        decoded_content = content_bytes.decode("utf-8", errors="replace")

    # Detect delimiter
    delimiters = [",", ";", "\t", "|"]
    detected_delimiter = ","
    
    # Analyze the first 4096 bytes
    sample = decoded_content[:4096]
    if sample:
        try:
            sniffer = csv.Sniffer()
            # Sniff might fail if lines are complex or too short, so wrap in try-except
            dialect = sniffer.sniff(sample, delimiters=delimiters)
            detected_delimiter = dialect.delimiter
        except Exception:
            # Fallback: Count occurrences in the first few lines
            line = sample.split("\n")[0]
            max_count = -1
            for d in delimiters:
                count = line.count(d)
                if count > max_count:
                    max_count = count
                    detected_delimiter = d

    return detected_delimiter, detected_encoding

def map_headers(columns: List[str]) -> Dict[str, str]:
    """
    Maps CSV headers to standard fields using aliases.
    Returns a dict mapping standard fields to original CSV column names.
    """
    mapping = {}
    normalized_cols = [c.lower().strip().replace("_", " ").replace("-", " ").replace(".", "") for c in columns]
    
    for std_field, aliases in COLUMN_ALIASES.items():
        best_match = None
        best_match_score = -1  # 2: exact match, 1: alias in header, 0: header in alias
        
        for i, col in enumerate(columns):
            norm_col = normalized_cols[i]
            if norm_col in aliases:
                best_match = col
                best_match_score = 2
                break
            elif any(alias in norm_col for alias in aliases):
                if best_match_score < 1:
                    best_match = col
                    best_match_score = 1
            elif any(norm_col in alias for alias in aliases):
                if best_match_score < 0:
                    best_match = col
                    best_match_score = 0
                    
        if best_match:
            mapping[std_field] = best_match
            
    return mapping

def parse_csv_to_generator(content_bytes: bytes) -> Generator[Dict[str, Any], None, None]:
    """
    Parses CSV content bytes, maps headers, and yields raw records.
    Optimized for memory by using pandas streaming with chunksize.
    """
    delimiter, encoding = detect_delimiter_and_encoding(content_bytes)
    logger.info(f"Parsing CSV with delimiter={repr(delimiter)}, encoding={encoding}")
    
    # Read headers to perform alias mapping
    stream = io.StringIO(content_bytes.decode(encoding, errors="replace"))
    try:
        # Read the first line manually to check for empty file
        first_line = stream.readline()
        if not first_line:
            raise ValueError("CSV file is empty or lacks headers.")
        stream.seek(0)
        
        df_preview = pd.read_csv(io.StringIO(first_line), sep=delimiter)
        headers = df_preview.columns.tolist()
        if not headers or len(headers) == 0:
            raise ValueError("No columns detected in the CSV file.")
    except Exception as e:
        logger.error(f"Failed to read CSV headers: {e}")
        raise ValueError(f"Invalid CSV structure or empty file: {e}")
        
    header_mapping = map_headers(headers)
    logger.info(f"Mapped headers: {header_mapping}")
    
    # Reset stream for chunk reading
    stream = io.StringIO(content_bytes.decode(encoding, errors="replace"))
    chunksize = 1000
    try:
        for chunk in pd.read_csv(stream, sep=delimiter, chunksize=chunksize, dtype=str):
            # Replace NaN/None values with empty strings or None
            chunk = chunk.where(pd.notnull(chunk), None)
            
            for _, row in chunk.iterrows():
                import math
                row_dict = {
                    k: (None if (isinstance(v, float) and math.isnan(v)) or v is None or str(v) == "nan" else v)
                    for k, v in row.to_dict().items()
                }
                
                # Standardized record
                record = {
                    "_original_row": row_dict
                }
                
                # Populate standard fields if mapped
                for std_field, csv_col in header_mapping.items():
                    record[std_field] = row_dict.get(csv_col)
                
                yield record
    except Exception as e:
        logger.error(f"Error during streaming parse of CSV: {e}")
        raise ValueError(f"Failed to parse CSV rows: {str(e)}")
