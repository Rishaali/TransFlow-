import re
import logging
from typing import Dict, Any, List, Tuple, Optional

logger = logging.getLogger("app.services.cleaner")

# Null-like patterns: matches None, Null, NaN, N/A, na, -, etc.
NULL_PATTERNS = re.compile(r"^(null|none|nan|n/a|na|nil|\-|\b_+\b)$", re.IGNORECASE)

def is_null_like(val: Any) -> bool:
    if val is None:
        return True
    val_str = str(val).strip()
    if not val_str:
        return True
    return bool(NULL_PATTERNS.match(val_str))

def clean_string(val: Any) -> Tuple[Optional[str], List[str]]:
    """Trims whitespace and collapses multiple spaces."""
    if is_null_like(val):
        return None, ["Converted null-like value to None"]
        
    val_str = str(val).strip()
    # Replace multiple whitespaces/newlines with a single space
    cleaned = re.sub(r"\s+", " ", val_str)
    ops = []
    if cleaned != val_str:
        ops.append("Removed duplicate spaces and trimmed whitespace")
    else:
        ops.append("Trimmed whitespace")
    return cleaned, ops

def clean_name(val: Any) -> Tuple[Optional[str], List[str]]:
    """Cleans names by formatting them with title casing."""
    cleaned_str, ops = clean_string(val)
    if not cleaned_str:
        return None, ops
        
    # Title case names (e.g. john doe -> John Doe)
    title_name = cleaned_str.title()
    if title_name != cleaned_str:
        ops.append("Normalized capitalization to Title Case")
    return title_name, ops

def clean_email(val: Any) -> Tuple[Optional[str], List[str]]:
    """Cleans emails by converting to lowercase and stripping whitespace."""
    cleaned_str, ops = clean_string(val)
    if not cleaned_str:
        return None, ops
        
    lower_email = cleaned_str.lower()
    if lower_email != cleaned_str:
        ops.append("Converted email address to lowercase")
    return lower_email, ops

def clean_phone(val: Any) -> Tuple[Optional[str], List[str]]:
    """
    Cleans phone numbers. Removes non-digits, formats into E.164, 
    and infers country code if missing.
    """
    cleaned_str, ops = clean_string(val)
    if not cleaned_str:
        return None, ops
        
    # Remove standard non-digits except +
    digits_only = re.sub(r"[^\d+]", "", cleaned_str)
    ops.append("Removed non-numeric characters (spaces, dashes, parentheses)")
    
    if digits_only.startswith("+"):
        return digits_only, ops
        
    # Remove leading zeros
    orig_digits = digits_only
    digits_only = digits_only.lstrip("0")
    if orig_digits != digits_only:
        ops.append("Removed leading zeros")
        
    # Inferred country codes
    # If 10 digits and starts with 6,7,8,9 (common India mobile numbers)
    if len(digits_only) == 10 and digits_only[0] in "6789":
        inferred = f"+91{digits_only}"
        ops.append("Inferred +91 (India) country code for 10-digit mobile number")
        return inferred, ops
        
    # If 10 digits and starts with 2-9 (US/Canada)
    if len(digits_only) == 10:
        inferred = f"+1{digits_only}"
        ops.append("Inferred +1 (US/Canada) country code for 10-digit number")
        return inferred, ops
        
    # If 11 digits and starts with 1
    if len(digits_only) == 11 and digits_only.startswith("1"):
        inferred = f"+{digits_only}"
        ops.append("Formatted with leading plus sign (+1)")
        return inferred, ops
        
    # If it's already a clean string of digits, return it
    if digits_only:
        # If it doesn't match above, just return as +<digits>
        return f"+{digits_only}", ops + ["Added leading plus sign to digits"]
        
    return None, ops

def clean_urls(val: Any) -> Tuple[List[str], List[str]]:
    """Cleans URLs, splitting string lists, adding https prefix if missing."""
    if is_null_like(val):
        return [], ["Converted null-like URLs to empty list"]
        
    ops = []
    url_list = []
    if isinstance(val, list):
        url_list = val
    else:
        url_list = re.split(r"[\s,;]+", str(val))
        ops.append("Split URLs by delimiters (spaces, commas, semicolons)")
        
    cleaned_urls = []
    for u in url_list:
        u_clean = str(u).strip()
        if not u_clean or is_null_like(u_clean):
            continue
            
        # Ensure scheme
        if not u_clean.startswith("http://") and not u_clean.startswith("https://"):
            u_clean = "https://" + u_clean
            ops.append(f"Inferred 'https://' scheme for: {u}")
            
        cleaned_urls.append(u_clean)
        
    # Remove duplicates while preserving order
    unique_urls = []
    for u in cleaned_urls:
        if u not in unique_urls:
            unique_urls.append(u)
            
    if len(unique_urls) < len(cleaned_urls):
        ops.append("Removed duplicate URLs")
        
    return unique_urls, list(set(ops))

def clean_skills(val: Any) -> Tuple[List[str], List[str]]:
    """Splits skills, maps aliases/standard names, and sorts alphabetically."""
    if is_null_like(val):
        return [], ["Converted null-like skills to empty list"]
        
    ops = []
    skill_list = []
    if isinstance(val, list):
        skill_list = val
    else:
        skill_list = re.split(r"[,;\|/\n]+", str(val))
        ops.append("Split skills string by delimiters (, ; | / \\n)")
        
    cleaned_skills = []
    for s in skill_list:
        s_clean = str(s).strip()
        if not s_clean or is_null_like(s_clean):
            continue
            
        # Standardize capitalization of common skills
        lower_s = s_clean.lower()
        norm_s = s_clean
        
        # Mapping table for common technologies
        skill_map = {
            "python": "Python",
            "javascript": "JavaScript",
            "js": "JavaScript",
            "typescript": "TypeScript",
            "ts": "TypeScript",
            "fastapi": "FastAPI",
            "react": "React",
            "reactjs": "React",
            "react.js": "React",
            "node": "Node.js",
            "nodejs": "Node.js",
            "node.js": "Node.js",
            "vue": "Vue.js",
            "vuejs": "Vue.js",
            "vue.js": "Vue.js",
            "angular": "Angular",
            "postgresql": "PostgreSQL",
            "postgres": "PostgreSQL",
            "mongodb": "MongoDB",
            "mongo": "MongoDB",
            "docker": "Docker",
            "kubernetes": "Kubernetes",
            "k8s": "Kubernetes",
            "aws": "AWS",
            "gcp": "GCP",
            "azure": "Azure",
            "html": "HTML",
            "css": "CSS",
            "git": "Git",
            "mysql": "MySQL",
            "java": "Java",
            "c++": "C++",
            "c#": "C#",
            "go": "Go",
            "golang": "Go",
            "rust": "Rust"
        }
        
        if lower_s in skill_map:
            norm_s = skill_map[lower_s]
            if norm_s != s_clean:
                ops.append(f"Standardized technology name '{s_clean}' to '{norm_s}'")
        else:
            if s_clean.islower():
                norm_s = s_clean.title()
                ops.append(f"Capitalized lowercase skill: {norm_s}")
                
        cleaned_skills.append(norm_s)
        
    # Deduplicate skills case-insensitively
    unique_skills = []
    seen = set()
    for s in cleaned_skills:
        if s.lower() not in seen:
            seen.add(s.lower())
            unique_skills.append(s)
            
    if len(unique_skills) < len(cleaned_skills):
        ops.append("Removed duplicate skills")
        
    unique_skills.sort()
    ops.append("Sorted skills alphabetically")
    
    return unique_skills, list(set(ops))

def parse_education_string(edu_str: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Parses a raw education text column into structured items using regex rules."""
    ops = ["Parsed unstructured education string into structured fields"]
    # Split on ; | newline tab
    parts = re.split(r"[;|\n\t]+", edu_str)
    items = []
    
    degrees_patterns = [
        (r"\bB\.?S\.?(?:c)?\b", "Bachelor of Science"),
        (r"\bM\.?S\.?(?:c)?\b", "Master of Science"),
        (r"\bB\.?Tech\b", "Bachelor of Technology"),
        (r"\bM\.?Tech\b", "Master of Technology"),
        (r"\bPh\.?D\b", "Doctor of Philosophy"),
        (r"\bB\.?A\b", "Bachelor of Arts"),
        (r"\bM\.?A\b", "Master of Arts"),
        (r"\bB\.?B\.?A\b", "Bachelor of Business Administration"),
        (r"\bM\.?B\.?A\b", "Master of Business Administration"),
        (r"\bBachelor(?:'s)?\b", "Bachelor's Degree"),
        (r"\bMaster(?:'s)?\b", "Master's Degree"),
        (r"\bDiploma\b", "Diploma"),
        (r"\bHSC\b", "High School"),
        (r"\bSSC\b", "Secondary School"),
        (r"\bMCA\b", "Master of Computer Applications"),
        (r"\bBCA\b", "Bachelor of Computer Applications"),
        (r"\bBE\b", "Bachelor of Engineering"),
        (r"\bME\b", "Master of Engineering"),
    ]

    # Metadata token pattern — skip parts that are purely metadata noise
    _META_RE = re.compile(
        r"^\s*(?:"
        r"experience\s*[:\-]?\s*\d+.*|"          # "Experience: 7 Years"
        r"\d+\s*(?:\+)?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)|"  # "7 Years Experience"
        r"exp\s*[:\-]?\s*\d+.*|"                 # "Exp: 7 yrs"
        r"graduation\s+year\s*[:\-]?\s*\d+|"     # "Graduation Year: 2019"
        r"\*\s+system\s+projection.*"             # "* System Projection..."
        r")\s*$",
        re.IGNORECASE
    )

    for part in parts:
        part = part.strip()
        if not part or is_null_like(part):
            continue

        # Skip metadata-only tokens
        if _META_RE.match(part):
            ops.append(f"Skipped metadata token: '{part[:60]}'")
            continue

        degree = None
        institution = None
        grad_year = None

        # Extract year (full 4-digit, 19xx or 20xx)
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", part)
        if year_match:
            grad_year = int(year_match.group(1))
            part = part.replace(year_match.group(0), "")
            ops.append(f"Extracted graduation year {grad_year}")
            
        # Extract degree
        for pattern, fullname in degrees_patterns:
            if re.search(pattern, part, re.IGNORECASE):
                degree = fullname
                ops.append(f"Inferred degree name '{fullname}' from abbreviation")
                break
                
        # Extract institution
        institution = None
        connectors = [r"\bat\b", r"\bfrom\b"]
        found_inst = False
        for conn in connectors:
            match_parts = re.split(conn, part, flags=re.IGNORECASE)
            if len(match_parts) > 1:
                right_side = match_parts[-1].strip()
                inst_match = re.search(
                    r"([^,\-()]+(?:University|College|Institute|School|IIT|MIT|Stanford|Harvard|Academy|Polytechnic)[^,\-()]*)", 
                    right_side, 
                    re.IGNORECASE
                )
                if inst_match:
                    institution = inst_match.group(1).strip()
                    found_inst = True
                    break
                else:
                    institution = right_side
                    found_inst = True
                    break
                    
        if not found_inst:
            inst_match = re.search(
                r"([^,\-()]+(?:University|College|Institute|School|IIT|MIT|Stanford|Harvard|Academy|Polytechnic)[^,\-()]*)", 
                part, 
                re.IGNORECASE
            )
            if inst_match:
                institution = inst_match.group(1).strip()
            else:
                clean_part = re.sub(r"^[^\w]+|[^\w]+$", "", part).strip()
                if clean_part:
                    institution = clean_part
                    
        # Final formatting
        if degree:
            degree = degree.strip()
        if institution:
            institution = re.sub(r"\s+", " ", institution)
            institution = re.sub(r"^[,\-\s\(\)]+|[,\-\s\(\)]+$", "", institution).strip()
            if len(institution) < 2 or is_null_like(institution):
                institution = None
            else:
                institution = institution.title()
                
        if degree or institution or grad_year:
            items.append({
                "degree": degree,
                "institution": institution,
                "graduation_year": grad_year
            })
            
    # Deduplicate items
    unique_items = []
    seen = set()
    for item in items:
        key = f"{item.get('degree')}|{item.get('institution')}|{item.get('graduation_year')}".lower()
        if key not in seen:
            seen.add(key)
            unique_items.append(item)
            
    if len(unique_items) < len(items):
        ops.append("Removed duplicate education records")
        
    return unique_items, list(set(ops))

def parse_experience_string(exp_str: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Parses a raw experience text column into structured job items."""
    ops = ["Parsed unstructured experience string into structured fields"]
    parts = re.split(r"[;\n\t]+", exp_str)
    items = []
    
    for part in parts:
        part = part.strip()
        if not part or is_null_like(part):
            continue
            
        job_title = None
        company = None
        start_date = None
        end_date = None
        description = None
        
        # Match date ranges
        date_range_match = re.search(
            r"\b(19\d{2}|20\d{2})\b\s*(?:\-|to)\s*(\b(19\d{2}|20\d{2})\b|present|current|now)",
            part,
            re.IGNORECASE
        )
        if date_range_match:
            start_date = date_range_match.group(1)
            end_val = date_range_match.group(2)
            if end_val.lower() in ["present", "current", "now"]:
                end_date = "Present"
            else:
                end_date = end_val
            part = part.replace(date_range_match.group(0), "")
            ops.append(f"Extracted employment range: {start_date} - {end_date}")
        else:
            single_year = re.search(r"\b(19\d{2}|20\d{2})\b", part)
            if single_year:
                start_date = single_year.group(1)
                part = part.replace(single_year.group(0), "")
                ops.append(f"Extracted single date / start year: {start_date}")
                
        # Split job title and company
        if " at " in part or " AT " in part:
            split_part = re.split(r"\bat\b", part, flags=re.IGNORECASE)
            job_title = split_part[0].strip()
            company = split_part[1].strip()
        elif " - " in part:
            split_part = part.split(" - ")
            job_title = split_part[0].strip()
            company = split_part[1].strip()
        else:
            # Fallback
            company_keywords = ["Inc", "Corp", "LLC", "Ltd", "Google", "Meta", "Microsoft", "Apple", "Amazon", "Stripe", "Netflix"]
            found_company = False
            for kw in company_keywords:
                match = re.search(rf"\b{kw}\b", part, re.IGNORECASE)
                if match:
                    start_idx = match.start()
                    job_title = part[:start_idx].strip()
                    company = part[start_idx:].strip()
                    found_company = True
                    break
            if not found_company:
                job_title = part.strip()
                company = None
                
        # Clean formatting
        if job_title:
            job_title = re.sub(r"^[,\-\s\(\)]+|[,\-\s\(\)]+$", "", job_title).strip()
            if is_null_like(job_title):
                job_title = None
            else:
                job_title = job_title.title()
                
        if company:
            company = re.sub(r"^[,\-\s\(\)]+|[,\-\s\(\)]+$", "", company).strip()
            if is_null_like(company):
                company = None
            else:
                company = company.title()
                
        if job_title or company:
            items.append({
                "job_title": job_title,
                "company": company,
                "start_date": start_date,
                "end_date": end_date,
                "description": None
            })
            
    return items, ops

def clean_languages(val: Any) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Cleans languages and splits them into structured objects (language, proficiency)."""
    if is_null_like(val):
        return [], ["Converted null-like languages to empty list"]
        
    ops = []
    lang_list = []
    if isinstance(val, list):
        lang_list = val
    else:
        lang_list = re.split(r"[,;\|]+", str(val))
        ops.append("Split languages string by delimiters (, ; |)")
        
    cleaned_langs = []
    for lang in lang_list:
        lang_clean = str(lang).strip()
        if not lang_clean or is_null_like(lang_clean):
            continue
            
        language = lang_clean
        proficiency = None
        
        # Look for proficiency inside parentheses (e.g. English (Fluent))
        prof_match = re.search(r"\(([^)]+)\)", lang_clean)
        if prof_match:
            proficiency = prof_match.group(1).strip()
            language = lang_clean.replace(prof_match.group(0), "").strip()
            ops.append(f"Extracted proficiency '{proficiency}' from language '{language}'")
        elif " - " in lang_clean:
            parts = lang_clean.split(" - ")
            language = parts[0].strip()
            proficiency = parts[1].strip()
            ops.append(f"Extracted proficiency '{proficiency}' from language '{language}'")
            
        cleaned_langs.append({
            "language": language.title(),
            "proficiency": proficiency.title() if proficiency else None
        })
        
    # Deduplicate
    unique_langs = []
    seen = set()
    for item in cleaned_langs:
        key = item["language"].lower()
        if key not in seen:
            seen.add(key)
            unique_langs.append(item)
            
    if len(unique_langs) < len(cleaned_langs):
        ops.append("Removed duplicate languages")
        
    return unique_langs, list(set(ops))

def clean_certifications(val: Any) -> Tuple[List[str], List[str]]:
    """Cleans certifications, splits string list, and sorts alphabetically."""
    if is_null_like(val):
        return [], ["Converted null-like certifications to empty list"]
        
    ops = []
    certs_list = []
    if isinstance(val, list):
        certs_list = val
    else:
        certs_list = re.split(r"[,;\|\n]+", str(val))
        ops.append("Split certifications string by delimiters (, ; | \\n)")
        
    cleaned_certs = []
    for c in certs_list:
        c_clean = str(c).strip()
        if not c_clean or is_null_like(c_clean):
            continue
        cleaned_certs.append(c_clean.title())
        
    unique_certs = []
    seen = set()
    for c in cleaned_certs:
        if c.lower() not in seen:
            seen.add(c.lower())
            unique_certs.append(c)
            
    if len(unique_certs) < len(cleaned_certs):
        ops.append("Removed duplicate certifications")
        
    unique_certs.sort()
    ops.append("Sorted certifications alphabetically")
    
    return unique_certs, list(set(ops))

def clean_location(val: Any) -> Tuple[Optional[str], List[str]]:
    """Cleans location string."""
    cleaned, ops = clean_string(val)
    if cleaned:
        title_loc = cleaned.title()
        if title_loc != cleaned:
            ops.append("Title-cased location string")
            cleaned = title_loc
    return cleaned, ops

def clean_record(raw_record: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, List[str]], Dict[str, int]]:
    """
    Main clean function that processes a single raw record.
    Returns:
        cleaned_record (dict): Cleaned values.
        operations_applied (dict): Mapping of field name -> operations list.
        stats (dict): Stats counts of normalized, corrected, missing, inferred.
    """
    cleaned_record = {}
    operations_applied = {}
    stats = {"normalized": 0, "corrected": 0, "missing": 0, "inferred": 0}
    
    # 1. Full Name
    raw_name = raw_record.get("full_name")
    if is_null_like(raw_name):
        # Try merging first name and last name
        first = raw_record.get("first_name")
        last = raw_record.get("last_name")
        if not is_null_like(first) or not is_null_like(last):
            raw_name = f"{str(first or '').strip()} {str(last or '').strip()}".strip()
            name_val, name_ops = clean_name(raw_name)
            name_ops.insert(0, "Merged first_name and last_name into full_name")
            stats["inferred"] += 1
        else:
            name_val, name_ops = None, ["No name values found"]
            stats["missing"] += 1
    else:
        name_val, name_ops = clean_name(raw_name)
        stats["normalized"] += 1
    cleaned_record["full_name"] = name_val
    operations_applied["full_name"] = name_ops
    
    # 2. Email
    raw_email = raw_record.get("email")
    if is_null_like(raw_email):
        email_val, email_ops = None, ["Email is missing"]
        stats["missing"] += 1
    else:
        email_val, email_ops = clean_email(raw_email)
        stats["normalized"] += 1
    cleaned_record["email"] = email_val
    operations_applied["email"] = email_ops
    
    # 3. Phone
    raw_phone = raw_record.get("phone")
    if is_null_like(raw_phone):
        phone_val, phone_ops = None, ["Phone is missing"]
        stats["missing"] += 1
    else:
        phone_val, phone_ops = clean_phone(raw_phone)
        if any("Inferred" in op for op in phone_ops):
            stats["inferred"] += 1
        else:
            stats["normalized"] += 1
    cleaned_record["phone"] = phone_val
    operations_applied["phone"] = phone_ops
    
    # 4. Location
    raw_loc = raw_record.get("location")
    if is_null_like(raw_loc):
        loc_val, loc_ops = None, ["Location is missing"]
        stats["missing"] += 1
    else:
        loc_val, loc_ops = clean_location(raw_loc)
        stats["normalized"] += 1
    cleaned_record["location"] = loc_val
    operations_applied["location"] = loc_ops
    
    # 5. URLs
    raw_urls = raw_record.get("urls")
    url_val, url_ops = clean_urls(raw_urls)
    if not url_val:
        stats["missing"] += 1
    else:
        if any("Inferred" in op for op in url_ops):
            stats["inferred"] += 1
        else:
            stats["normalized"] += 1
    cleaned_record["urls"] = url_val
    operations_applied["urls"] = url_ops
    
    # 6. Skills
    raw_skills = raw_record.get("skills")
    skills_val, skills_ops = clean_skills(raw_skills)
    if not skills_val:
        stats["missing"] += 1
    else:
        stats["normalized"] += 1
    cleaned_record["skills"] = skills_val
    operations_applied["skills"] = skills_ops
    
    # 7. Education
    raw_edu = raw_record.get("education")
    if is_null_like(raw_edu):
        edu_val, edu_ops = [], ["Education info is missing"]
        stats["missing"] += 1
    else:
        if isinstance(raw_edu, str):
            edu_val, edu_ops = parse_education_string(raw_edu)
            stats["corrected"] += 1
        else:
            edu_val, edu_ops = [], ["Invalid education data format"]
            stats["missing"] += 1
    cleaned_record["education"] = edu_val
    operations_applied["education"] = edu_ops
    
    # 8. Experience
    raw_exp = raw_record.get("experience")
    if is_null_like(raw_exp):
        exp_val, exp_ops = [], ["Work experience is missing"]
        stats["missing"] += 1
    else:
        if isinstance(raw_exp, str):
            exp_val, exp_ops = parse_experience_string(raw_exp)
            stats["corrected"] += 1
        else:
            exp_val, exp_ops = [], ["Invalid experience data format"]
            stats["missing"] += 1
    cleaned_record["experience"] = exp_val
    operations_applied["experience"] = exp_ops

    # 8b. years_experience — scan all raw text fields for "Experience: N years" patterns
    #     Handles cases where the CSV packs this into education or other combined columns.
    _EXP_YEARS_RE = re.compile(
        r"(?:experience\s*[:\-]?\s*|exp\s*[:\-]?\s*|experience\s+of\s+)"
        r"(\d+(?:\.\d+)?)"
        r"\s*(?:\+)?\s*(?:years?|yrs?)",
        re.IGNORECASE
    )
    _YEARS_EXP_RE = re.compile(
        r"(\d+(?:\.\d+)?)\s*(?:\+)?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)",
        re.IGNORECASE
    )
    years_exp_val = None
    years_exp_ops = ["Years of experience not found in raw data"]
    # Search through all raw string values
    for _field_val in raw_record.values():
        if not isinstance(_field_val, str):
            continue
        m = _EXP_YEARS_RE.search(_field_val) or _YEARS_EXP_RE.search(_field_val)
        if m:
            try:
                years_exp_val = float(m.group(1))
                years_exp_ops = [f"Extracted years_experience={years_exp_val} from raw field value"]
                stats["inferred"] += 1
            except (ValueError, IndexError):
                pass
            break
    cleaned_record["years_experience"] = years_exp_val
    operations_applied["years_experience"] = years_exp_ops
    
    # 9. Languages
    raw_langs = raw_record.get("languages")
    lang_val, lang_ops = clean_languages(raw_langs)
    if not lang_val:
        stats["missing"] += 1
    else:
        stats["normalized"] += 1
    cleaned_record["languages"] = lang_val
    operations_applied["languages"] = lang_ops
    
    # 10. Certifications
    raw_certs = raw_record.get("certifications")
    certs_val, certs_ops = clean_certifications(raw_certs)
    if not certs_val:
        stats["missing"] += 1
    else:
        stats["normalized"] += 1
    cleaned_record["certifications"] = certs_val
    operations_applied["certifications"] = certs_ops
    
    return cleaned_record, operations_applied, stats
