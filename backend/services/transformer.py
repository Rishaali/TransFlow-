import re
import logging
from typing import Dict, Any, List, Tuple, Optional
from backend.services.cleaner import clean_record, is_null_like

logger = logging.getLogger("app.services.transformer")

def normalize_degree(degree: Optional[str]) -> Tuple[Optional[str], List[str]]:
    """Standardizes degree abbreviations to full name equivalents."""
    if not degree:
        return None, []
        
    d = degree.strip().lower()
    ops = []
    
    mapping = {
        "b.tech": "Bachelor of Technology",
        "btech": "Bachelor of Technology",
        "b. tech": "Bachelor of Technology",
        "m.tech": "Master of Technology",
        "mtech": "Master of Technology",
        "m. tech": "Master of Technology",
        "b.s": "Bachelor of Science",
        "bs": "Bachelor of Science",
        "b.s.": "Bachelor of Science",
        "b.sc": "Bachelor of Science",
        "bsc": "Bachelor of Science",
        "m.s": "Master of Science",
        "ms": "Master of Science",
        "m.s.": "Master of Science",
        "m.sc": "Master of Science",
        "msc": "Master of Science",
        "mba": "Master of Business Administration",
        "m.b.a.": "Master of Business Administration",
        "phd": "Doctor of Philosophy",
        "ph.d": "Doctor of Philosophy",
        "ph.d.": "Doctor of Philosophy",
        "b.a": "Bachelor of Arts",
        "ba": "Bachelor of Arts",
        "b.a.": "Bachelor of Arts",
        "m.a": "Master of Arts",
        "ma": "Master of Arts",
        "m.a.": "Master of Arts",
        "bba": "Bachelor of Business Administration",
        "b.b.a.": "Bachelor of Business Administration"
    }
    
    if d in mapping:
        val = mapping[d]
        ops.append(f"Standardized degree '{degree}' to '{val}'")
        return val, ops
        
    return degree.title(), []

def normalize_company(company: Optional[str]) -> Tuple[Optional[str], List[str]]:
    """Removes common corporate suffixes (Inc, LLC, Corp, Ltd, Pvt) and standardizes."""
    if not company:
        return None, []
        
    c = company.strip()
    ops = []
    
    # Suffix regex supporting trailing dots and spaces
    suffixes = [
        r"\binc(?:orporated)?\b\.?",
        r"\bllc\b\.?",
        r"\bltd\b\.?",
        r"\bco(?:rp)?\b\.?",
        r"\bcorporation\b\.?",
        r"\bpvt\b\.?",
        r"\bprivate\b\.?"
    ]
    
    cleaned = c
    for s in suffixes:
        cleaned_new = re.sub(s, "", cleaned, flags=re.IGNORECASE).strip()
        if cleaned_new != cleaned:
            ops.append(f"Removed corporate suffix from company name: '{c}'")
            cleaned = cleaned_new
            
    # Remove trailing/leading punctuation
    cleaned = re.sub(r"^[,\-\s\.]+|[,\-\s\.]+$", "", cleaned).strip()
    if not cleaned:
        return c.title(), ops
        
    title_company = cleaned.title()
    if title_company != c:
        ops.append(f"Normalized company name capitalization: '{title_company}'")
        
    return title_company, ops

def normalize_job_title(title: Optional[str]) -> Tuple[Optional[str], List[str]]:
    """Standardizes job titles to standard industry equivalents."""
    if not title:
        return None, []
        
    t = title.strip().lower()
    ops = []
    
    # Common mappings
    mapping = {
        "sde": "Software Engineer",
        "software developer": "Software Engineer",
        "sde 1": "Software Engineer",
        "sde 2": "Software Engineer",
        "sde 3": "Software Engineer",
        "sde-i": "Software Engineer",
        "sde-ii": "Software Engineer",
        "sde-iii": "Software Engineer",
        "software programmer": "Software Engineer",
        "sr. software engineer": "Senior Software Engineer",
        "sr software engineer": "Senior Software Engineer",
        "senior software engineer": "Senior Software Engineer",
        "senior sde": "Senior Software Engineer",
        "senior developer": "Senior Software Engineer",
        "senior software developer": "Senior Software Engineer",
        "fullstack developer": "Full Stack Engineer",
        "full stack developer": "Full Stack Engineer",
        "fullstack engineer": "Full Stack Engineer",
        "full-stack developer": "Full Stack Engineer",
        "full-stack engineer": "Full Stack Engineer",
        "backend developer": "Backend Engineer",
        "backend engineer": "Backend Engineer",
        "back-end developer": "Backend Engineer",
        "back-end engineer": "Backend Engineer",
        "frontend developer": "Frontend Engineer",
        "frontend engineer": "Frontend Engineer",
        "front-end developer": "Frontend Engineer",
        "front-end engineer": "Frontend Engineer",
        "tech lead": "Tech Lead",
        "technical lead": "Tech Lead",
        "engineering lead": "Tech Lead",
        "lead engineer": "Tech Lead",
        "qa engineer": "QA Engineer",
        "qa analyst": "QA Engineer",
        "quality assurance engineer": "QA Engineer",
        "data scientist": "Data Scientist",
        "data analyst": "Data Analyst",
        "machine learning engineer": "Machine Learning Engineer",
        "ml engineer": "Machine Learning Engineer"
    }
    
    if t in mapping:
        val = mapping[t]
        ops.append(f"Standardized job title '{title}' to '{val}'")
        return val, ops
        
    title_val = title.title()
    return title_val, []

def merge_education(education_list: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Merges duplicate education items based on same school and degree."""
    merged = {}
    ops = []
    
    for item in education_list:
        inst = item.get("institution") or ""
        deg = item.get("degree") or ""
        
        # Normalize fields first
        norm_deg, deg_ops = normalize_degree(deg)
        ops.extend(deg_ops)
        
        # key on normalized versions
        key_inst = inst.lower().strip()
        key_deg = (norm_deg or "").lower().strip()
        key = (key_inst, key_deg)
        
        if not key_inst and not key_deg:
            continue
            
        if key not in merged:
            merged[key] = {
                "degree": norm_deg,
                "institution": inst.title() if inst else None,
                "graduation_year": item.get("graduation_year")
            }
        else:
            existing = merged[key]
            # If graduation year is missing in existing but exists in duplicate, merge it
            if not existing["graduation_year"] and item.get("graduation_year"):
                existing["graduation_year"] = item.get("graduation_year")
                ops.append(f"Merged duplicate education at '{inst}', updated graduation year")
            else:
                ops.append(f"Merged duplicate education at '{inst}'")
                
    return list(merged.values()), list(set(ops))

def merge_experience(experience_list: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Merges experience records with identical company and job title."""
    merged = {}
    ops = []
    
    for item in experience_list:
        comp = item.get("company") or ""
        title = item.get("job_title") or ""
        
        # Normalize company and job title first
        norm_comp, comp_ops = normalize_company(comp)
        norm_title, title_ops = normalize_job_title(title)
        ops.extend(comp_ops)
        ops.extend(title_ops)
        
        # key on normalized versions
        key_comp = (norm_comp or "").lower().strip()
        key_title = (norm_title or "").lower().strip()
        key = (key_comp, key_title)
        
        if not key_comp and not key_title:
            continue
            
        if key not in merged:
            merged[key] = {
                "job_title": norm_title,
                "company": norm_comp,
                "start_date": item.get("start_date"),
                "end_date": item.get("end_date"),
                "description": item.get("description")
            }
        else:
            existing = merged[key]
            # Merge dates/desc if missing
            if not existing["start_date"] and item.get("start_date"):
                existing["start_date"] = item.get("start_date")
            if not existing["end_date"] and item.get("end_date"):
                existing["end_date"] = item.get("end_date")
            ops.append(f"Merged duplicate work experience at '{norm_comp}' as '{norm_title}'")
            
    return list(merged.values()), list(set(ops))

def transform_record(raw_record: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, List[str]], Dict[str, int]]:
    """
    Transforms raw parsed candidate data, running it through the cleaner 
    and applying deterministic Business Rules.
    """
    # 1. Run Cleaner
    cleaned, ops, stats = clean_record(raw_record)
    
    # 2. Run Business Rules / Normalization on Education
    if cleaned["education"]:
        merged_edu, edu_ops = merge_education(cleaned["education"])
        cleaned["education"] = merged_edu
        ops["education"].extend(edu_ops)
        
    # 3. Run Business Rules / Normalization on Experience
    if cleaned["experience"]:
        merged_exp, exp_ops = merge_experience(cleaned["experience"])
        cleaned["experience"] = merged_exp
        ops["experience"].extend(exp_ops)
        
    # 4. Clean company names in certifications/dedup
    if cleaned["certifications"]:
        merged_certs = []
        cert_ops = []
        for c in cleaned["certifications"]:
            if c not in merged_certs:
                merged_certs.append(c)
        if len(merged_certs) < len(cleaned["certifications"]):
            cert_ops.append("Merged duplicate certifications")
        cleaned["certifications"] = merged_certs
        ops["certifications"].extend(cert_ops)
        
    # Standardize all operation messages
    for k in ops:
        ops[k] = list(set(ops[k]))
        if not ops[k]:
            ops[k] = ["Field is valid and unchanged"]
            
    return cleaned, ops, stats
