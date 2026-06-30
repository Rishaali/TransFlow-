"""
resume_parser.py
----------------
Extracts structured candidate data from PDF and DOCX resume files.
Pipeline: Raw Bytes → Text Extraction → Field Detection (regex + heuristics)
"""
import re
import io
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger("app.services.resume_parser")

# ─── Regex patterns ────────────────────────────────────────────────────────────

EMAIL_RE = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", re.IGNORECASE
)
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s\-.]?)?"          # optional country code
    r"(?:\(?\d{2,4}\)?[\s\-.]?)"        # area code
    r"\d{3,4}[\s\-.]?\d{3,5}",          # number
    re.IGNORECASE
)
LINKEDIN_RE = re.compile(r"linkedin\.com/in/[\w\-]+", re.IGNORECASE)
GITHUB_RE   = re.compile(r"github\.com/[\w\-]+", re.IGNORECASE)
URL_RE      = re.compile(r"https?://[^\s,;\"'<>]+", re.IGNORECASE)

YEAR_RE     = re.compile(r"\b(19|20)\d{2}\b")
DATE_RE     = re.compile(
    r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[.,]?\s*)?"
    r"\b((?:19|20)\d{2})\b",
    re.IGNORECASE
)
MONTH_MAP = {
    "jan": "01", "feb": "02", "mar": "03", "apr": "04",
    "may": "05", "jun": "06", "jul": "07", "aug": "08",
    "sep": "09", "oct": "10", "nov": "11", "dec": "12",
}

SKILL_KEYWORDS = [
    # Languages
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
    "swift", "kotlin", "php", "ruby", "scala", "r", "matlab", "sql",
    # Frameworks
    "react", "angular", "vue", "next.js", "node.js", "django", "flask",
    "fastapi", "spring", "express", "laravel", "rails",
    # Cloud / DevOps
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible",
    "jenkins", "github actions", "ci/cd",
    # Data / ML
    "pandas", "numpy", "tensorflow", "pytorch", "scikit-learn", "spark",
    "kafka", "airflow", "dbt", "tableau", "power bi",
    # Databases
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "cassandra",
    "dynamodb", "sqlite",
    # Tools
    "git", "linux", "rest api", "graphql", "microservices", "agile", "scrum",
]

SECTION_HEADERS = {
    "experience": ["experience", "employment", "work history", "career", "professional background"],
    "education": ["education", "academic", "qualification", "degree"],
    "skills": ["skills", "technologies", "technical skills", "competencies", "expertise"],
    "certifications": ["certification", "certifications", "certificates", "credentials"],
    "languages": ["languages", "language skills"],
    "summary": ["summary", "objective", "about me", "profile", "professional summary"],
}


# ─── Text Extraction ───────────────────────────────────────────────────────────

def extract_text_from_pdf(content_bytes: bytes) -> str:
    """Extract raw text from a PDF file using pdfplumber."""
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(io.BytesIO(content_bytes)) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                
                # Extract link annotations to catch hidden hyperlinks (e.g. from Canva, Overleaf, Word)
                links = []
                annots = getattr(page, "annots", []) or []
                for annot in annots:
                    if isinstance(annot, dict):
                        uri = annot.get("uri") or (annot.get("A") or {}).get("URI")
                        if uri and isinstance(uri, str):
                            links.append(uri)
                
                if hasattr(page, "hyperlinks") and page.hyperlinks:
                    for hl in page.hyperlinks:
                        uri = hl.get("uri")
                        if uri and isinstance(uri, str):
                            links.append(uri)
                            
                if links:
                    t += "\n" + "\n".join(links)
                
                if t:
                    text_parts.append(t)
        return "\n".join(text_parts)
    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        raise ValueError(f"Could not extract text from PDF: {e}")


def extract_text_from_docx(content_bytes: bytes) -> str:
    """Extract raw text from a DOCX file using python-docx."""
    try:
        from docx import Document
        doc = Document(io.BytesIO(content_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text.strip())
        return "\n".join(paragraphs)
    except Exception as e:
        logger.error(f"DOCX extraction failed: {e}")
        raise ValueError(f"Could not extract text from DOCX: {e}")


# ─── Field Extraction Helpers ──────────────────────────────────────────────────

def extract_emails(text: str) -> List[str]:
    found = list(set(EMAIL_RE.findall(text)))
    return [e.lower().strip() for e in found]


def extract_phones(text: str) -> List[str]:
    found = PHONE_RE.findall(text)
    cleaned = []
    seen = set()
    for p in found:
        digits = re.sub(r"\D", "", p)
        if len(digits) >= 7 and digits not in seen:
            seen.add(digits)
            cleaned.append(p.strip())
    return cleaned


def extract_links(text: str) -> Dict[str, Any]:
    linkedin = None
    github = None
    portfolio = None
    other = []

    li_match = LINKEDIN_RE.search(text)
    if li_match:
        linkedin = "https://" + li_match.group(0)

    gh_match = GITHUB_RE.search(text)
    if gh_match:
        github = "https://" + gh_match.group(0)

    for url in URL_RE.findall(text):
        if "linkedin" in url.lower() and not linkedin:
            linkedin = url
        elif "github" in url.lower() and not github:
            github = url
        elif url not in [linkedin, github]:
            # Consider first non-linkedin/github URL as portfolio
            if not portfolio and any(k in url.lower() for k in ["portfolio", "personal", "me.", "dev.", "io", "work"]):
                portfolio = url
            elif url not in other and url != linkedin and url != github:
                other.append(url)

    return {"linkedin": linkedin, "github": github, "portfolio": portfolio, "other": other[:3]}


def extract_full_name(lines: List[str]) -> Optional[str]:
    """Heuristic: candidate name is usually one of the first non-empty lines, 2-4 words, title-case."""
    for line in lines[:8]:
        line = line.strip()
        if not line:
            continue
        # Skip lines that look like emails, phones, URLs
        if "@" in line or re.search(r"\d{5,}", line) or "http" in line:
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(w[0].isupper() for w in words if w.isalpha()):
            return " ".join(words)
    return None


def extract_headline(lines: List[str], name: Optional[str]) -> Optional[str]:
    """Second meaningful line after name - often a job title/headline."""
    found_name = False
    for line in lines[:12]:
        line = line.strip()
        if not line:
            continue
        if name and name.lower() in line.lower():
            found_name = True
            continue
        if found_name and len(line) > 5 and "@" not in line and not re.search(r"\d{7,}", line):
            if len(line.split()) <= 10:
                return line
    return None


def split_into_sections(text: str) -> Dict[str, str]:
    """Split resume text into labeled sections."""
    lines = text.split("\n")
    sections: Dict[str, List[str]] = {"header": []}
    current_section = "header"

    for line in lines:
        stripped = line.strip().lower()
        matched = False
        for sec_key, headers in SECTION_HEADERS.items():
            if any(stripped == h or stripped.startswith(h + ":") or stripped.startswith(h + " ") for h in headers):
                current_section = sec_key
                matched = True
                break
        if not matched:
            sections.setdefault(current_section, []).append(line)

    return {k: "\n".join(v) for k, v in sections.items()}


def extract_skills(text: str) -> List[Dict[str, Any]]:
    """Find canonical skills in the text."""
    text_lower = text.lower()
    found = []
    for skill in SKILL_KEYWORDS:
        pattern = r"\b" + re.escape(skill) + r"\b"
        if re.search(pattern, text_lower):
            # Simple confidence: higher if in skills section, lower otherwise
            found.append({
                "name": skill.title() if not any(c.isupper() for c in skill) else skill,
                "confidence": 90.0,
                "sources": ["resume"]
            })
    return found


def normalize_date_to_yyyymm(date_str: str) -> Optional[str]:
    """Convert date string like 'Jan 2020', '2020', 'January 2020' to YYYY-MM."""
    if not date_str:
        return None
    ds = date_str.strip().lower()
    # Check for month + year
    m = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[.,\s]+(\d{4})", ds)
    if m:
        month = MONTH_MAP.get(m.group(1)[:3], "01")
        return f"{m.group(2)}-{month}"
    # Just year
    y = YEAR_RE.search(ds)
    if y:
        return f"{y.group(0)}-01"
    return None


def extract_experience(section_text: str) -> List[Dict[str, Any]]:
    """Parse experience section into structured items."""
    items = []
    # Split on blank lines or lines that start with what looks like a company/title
    blocks = re.split(r"\n{2,}", section_text.strip())
    
    for block in blocks:
        block = block.strip()
        if not block or len(block) < 5:
            continue
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if not lines:
            continue

        # Extract dates from the block
        date_matches = re.findall(
            r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[.,\s]*\d{4}|\d{4})"
            r"[\s\-–—to]+?((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[.,\s]*\d{4}|\d{4}|present|current|now)",
            block.lower()
        )
        start_date = end_date = None
        if date_matches:
            start_raw, end_raw = date_matches[0]
            start_date = normalize_date_to_yyyymm(start_raw)
            if end_raw in ("present", "current", "now"):
                end_date = "Present"
            else:
                end_date = normalize_date_to_yyyymm(end_raw)

        # First line = title or company
        title = lines[0] if lines else None
        company = lines[1] if len(lines) > 1 else None
        summary = " ".join(lines[2:])[:300] if len(lines) > 2 else None

        if title:
            items.append({
                "company": company,
                "title": title,
                "start": start_date,
                "end": end_date,
                "summary": summary
            })

    return items[:10]  # Cap at 10 entries


def extract_education(section_text: str) -> List[Dict[str, Any]]:
    """Parse education section into structured items."""
    items = []
    blocks = re.split(r"\n{2,}", section_text.strip())

    DEGREE_PATTERNS = [
        r"bachelor\w*", r"master\w*", r"b\.?tech", r"m\.?tech",
        r"b\.?sc", r"m\.?sc", r"b\.?e\.?", r"m\.?e\.?",
        r"ph\.?d", r"mba", r"b\.?a\.?", r"m\.?a\.",
        r"bachelor of \w+", r"master of \w+", r"doctor of \w+"
    ]
    degree_re = re.compile("|".join(DEGREE_PATTERNS), re.IGNORECASE)

    for block in blocks:
        block = block.strip()
        if not block or len(block) < 5:
            continue
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if not lines:
            continue

        institution = None
        degree = None
        field = None
        end_year = None

        # Find the graduation/end year — prefer the LAST year in a date range.
        # Pattern: "2020 - 2024", "2020–2024", "Sep 2020 – May 2024", etc.
        range_match = re.search(
            r"\b((?:19|20)\d{2})\b"          # start year
            r"[\s\-–—to/]+?"                 # separator
            r"\b((?:19|20)\d{2})\b",         # end year
            block
        )
        if range_match:
            end_year = int(range_match.group(2))
        else:
            # No range: take the last year found in the block
            all_years = YEAR_RE.findall(block)
            if all_years:
                end_year = int(all_years[-1])

        # Find degree line
        for line in lines:
            dm = degree_re.search(line)
            if dm and not degree:
                degree = line
                # Try to extract field from same line (e.g., "B.Tech in Computer Science")
                field_match = re.search(r"in\s+(.+)$", line, re.IGNORECASE)
                if field_match:
                    field = field_match.group(1).strip()

        # Institution = first line that isn't the degree line
        for line in lines:
            if line != degree and not YEAR_RE.fullmatch(line.strip()):
                institution = line
                break

        if institution or degree:
            items.append({
                "institution": institution,
                "degree": degree,
                "field": field,
                "end_year": end_year
            })

    return items[:5]


def extract_certifications(section_text: str) -> List[str]:
    certs = []
    for line in section_text.split("\n"):
        line = re.sub(r"^[\s\-•*]+", "", line).strip()
        if line and len(line) > 5:
            certs.append(line)
    return list(set(certs))[:10]


def extract_languages(section_text: str) -> List[Dict[str, str]]:
    langs = []
    proficiency_keywords = ["native", "fluent", "proficient", "intermediate", "beginner", "basic", "advanced", "c1", "c2", "b1", "b2", "a1", "a2"]
    for line in section_text.split("\n"):
        line = line.strip()
        if not line or len(line) < 2:
            continue
        prof = None
        for pk in proficiency_keywords:
            if pk in line.lower():
                prof = pk.capitalize()
                break
        # Remove proficiency from language name
        lang = re.sub(r"[:\-–—,]+.*$", "", line).strip()
        if lang and 2 <= len(lang) <= 30:
            langs.append({"language": lang, "proficiency": prof})
    return langs[:10]


# ─── Main Parser Entry ─────────────────────────────────────────────────────────

def parse_resume(content_bytes: bytes, filename: str) -> Dict[str, Any]:
    """
    Main entry point: extract and structure all fields from a resume file.
    Returns a raw record dict compatible with the transformer pipeline.
    """
    ext = filename.lower().rsplit(".", 1)[-1]

    if ext == "pdf":
        text = extract_text_from_pdf(content_bytes)
        source_type = "resume_pdf"
    elif ext in ("docx", "doc"):
        text = extract_text_from_docx(content_bytes)
        source_type = "resume_docx"
    else:
        raise ValueError(f"Unsupported file type: .{ext}. Only PDF and DOCX are supported.")

    lines = [l for l in text.split("\n") if l.strip()]
    sections = split_into_sections(text)

    emails = extract_emails(text)
    phones = extract_phones(text)
    links = extract_links(text)
    full_name = extract_full_name(lines)
    headline = extract_headline(lines, full_name)
    skills = extract_skills(sections.get("skills", text))
    experience = extract_experience(sections.get("experience", ""))
    education = extract_education(sections.get("education", ""))
    certifications = extract_certifications(sections.get("certifications", ""))
    languages = extract_languages(sections.get("languages", ""))

    # Build location heuristic: scan for city-like patterns near phone/email
    location_text = sections.get("header", "")
    location_match = re.search(
        r"([A-Z][a-z]+(?:\s[A-Z][a-z]+)?),\s*([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)",
        location_text
    )
    location = {"city": None, "region": None, "country": None}
    if location_match:
        location["city"] = location_match.group(1)
        location["region"] = location_match.group(2)

    record = {
        "_source_type": source_type,
        "_raw_text": text[:2000],  # truncated for provenance
        "full_name": full_name,
        "emails": emails,
        "phones": phones,
        "links": links,
        "location": location,
        "headline": headline,
        "skills_raw": skills,
        "experience_raw": experience,
        "education_raw": education,
        "certifications": certifications,
        "languages": [{"language": l["language"], "proficiency": l.get("proficiency")} for l in languages],
    }

    logger.info(f"Parsed resume '{filename}': name={full_name}, emails={emails}, skills={len(skills)}")
    return record
