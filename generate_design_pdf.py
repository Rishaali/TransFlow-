"""
generate_design_pdf.py — TransFlow Technical Design One-Pager
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
import os

OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "TransFlow_TechnicalDesign_Eightfold.pdf")

# ── Colours ─────────────────────────────────────────────────────────────────
NAVY   = colors.HexColor("#0f172a")
INDIGO = colors.HexColor("#4f46e5")
VIOLET = colors.HexColor("#7c3aed")
SLATE  = colors.HexColor("#475569")
LIGHT  = colors.HexColor("#e2e8f0")
WHITE  = colors.white
AMBER  = colors.HexColor("#d97706")
ROSE   = colors.HexColor("#dc2626")
GREEN  = colors.HexColor("#16a34a")
LBLUE  = colors.HexColor("#eff6ff")
LGRAY  = colors.HexColor("#f8fafc")

W, H   = A4
MARGIN = 14 * mm
FULL_W = W - 2 * MARGIN
COL1   = FULL_W * 0.475
GAP    = FULL_W * 0.05
COL2   = FULL_W - COL1 - GAP

# ── Style helpers ────────────────────────────────────────────────────────────
_base = getSampleStyleSheet()["Normal"]

def PS(name, **kw):
    return ParagraphStyle(name, parent=_base, **kw)

TITLE  = PS("TL", fontSize=18, textColor=WHITE,  fontName="Helvetica-Bold", leading=22)
SUB    = PS("SB", fontSize=7.5,textColor=LIGHT,  fontName="Helvetica",      leading=10)
H2     = PS("H2", fontSize=8.5,textColor=INDIGO, fontName="Helvetica-Bold", leading=11,
            spaceBefore=3, spaceAfter=2)
BODY   = PS("BD", fontSize=7,  textColor=NAVY,   fontName="Helvetica",      leading=10,
            alignment=TA_JUSTIFY, spaceAfter=1)
MONO   = PS("MN", fontSize=6.5,textColor=INDIGO, fontName="Courier",        leading=9)
SMALL  = PS("SM", fontSize=6,  textColor=SLATE,  fontName="Helvetica",      leading=8)
FOOT   = PS("FT", fontSize=5.5,textColor=SLATE,  fontName="Helvetica",      leading=8,
            alignment=TA_CENTER)

def p(text, style=BODY): return Paragraph(text, style)
def bp(text):             return p(f"• {text}")
def h2(text):             return p(f"<b>{text}</b>", H2)
def mono(text):           return p(text, MONO)
def small(text):          return p(text, SMALL)


# ── Cell style for tables ────────────────────────────────────────────────────
GRID_STYLE = [
    ("ROWBACKGROUNDS", (0,0), (-1,-1), [LGRAY, WHITE]),
    ("GRID",           (0,0), (-1,-1),  0.3, LIGHT),
    ("LEFTPADDING",    (0,0), (-1,-1),  3),
    ("RIGHTPADDING",   (0,0), (-1,-1),  3),
    ("TOPPADDING",     (0,0), (-1,-1),  2),
    ("BOTTOMPADDING",  (0,0), (-1,-1),  2),
    ("VALIGN",         (0,0), (-1,-1), "TOP"),
]


def build():
    doc = SimpleDocTemplate(OUT_PATH, pagesize=A4,
                            leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=MARGIN,  bottomMargin=MARGIN)
    story = []

    # ── HEADER BANNER ────────────────────────────────────────────────────────
    hdr = Table([[
        p("<b>TransFlow</b>", TITLE),
        p("Candidate Profile Normalization Pipeline · Technical Design One-Pager", SUB),
    ]], colWidths=[FULL_W * 0.30, FULL_W * 0.70])
    hdr.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), NAVY),
        ("VALIGN",       (0,0),(-1,-1), "MIDDLE"),
        ("LEFTPADDING",  (0,0),(-1,-1),  8),
        ("TOPPADDING",   (0,0),(-1,-1),  8),
        ("BOTTOMPADDING",(0,0),(-1,-1),  8),
    ]))

    sub_bar = Table([[
        p("<b><font color='#4f46e5'>Step 1 Deliverable</font></b>  ·  "
          "Eightfold.ai Assessment  ·  TransFlow v2.0",
          PS("SBR", fontSize=7, textColor=SLATE, fontName="Helvetica", leading=9))
    ]], colWidths=[FULL_W])
    sub_bar.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), LIGHT),
        ("LEFTPADDING",  (0,0),(-1,-1),  8),
        ("TOPPADDING",   (0,0),(-1,-1),  3),
        ("BOTTOMPADDING",(0,0),(-1,-1),  3),
    ]))

    story += [hdr, sub_bar, Spacer(1, 4*mm)]

    # ── § 1  PIPELINE (full width) ───────────────────────────────────────────
    story.append(h2("① Pipeline Architecture  —  9-Stage Processing Flow"))

    steps = [
        ("INPUT",       "#4f46e5", "CSV / PDF / DOCX"),
        ("PARSE",       "#7c3aed", "pandas · pdfplumber"),
        ("VALIDATE",    "#0891b2", "field rules / format"),
        ("CLEAN",       "#0e7490", "E.164 · normalize"),
        ("TRANSFORM",   "#0f766e", "merge edu / exp"),
        ("CONFIDENCE",  "#65a30d", "hybrid algorithm"),
        ("MERGE",       "#d97706", "fuzzy dedup"),
        ("PROJECT",     "#dc2626", "OutputConfig"),
        ("OUTPUT",      "#0f172a", "13-field JSON"),
    ]

    cw  = FULL_W / len(steps)
    row = []
    for label, hex_c, desc in steps:
        cell = Table(
            [[p(f"<b>{label}</b>",
                PS("SL", fontSize=5.5, textColor=WHITE, fontName="Helvetica-Bold",
                   leading=7, alignment=TA_CENTER))],
             [p(desc, PS("SD", fontSize=5, textColor=colors.HexColor(hex_c),
                         fontName="Helvetica", leading=6.5, alignment=TA_CENTER))]],
            colWidths=[cw - 2])
        cell.setStyle(TableStyle([
            ("BACKGROUND",   (0,0),(0,0), colors.HexColor(hex_c)),
            ("BACKGROUND",   (0,1),(0,1), LGRAY),
            ("LEFTPADDING",  (0,0),(-1,-1), 2),
            ("RIGHTPADDING", (0,0),(-1,-1), 2),
            ("TOPPADDING",   (0,0),(-1,-1), 2),
            ("BOTTOMPADDING",(0,0),(-1,-1), 2),
            ("BOX",          (0,0),(-1,-1), 0.4, LIGHT),
        ]))
        row.append(cell)

    story.append(Table([row], colWidths=[cw]*len(steps)))
    story.append(Spacer(1, 4*mm))

    # ── § 2  SCHEMA TABLE ────────────────────────────────────────────────────
    schema_fields = [
        ("candidate_id",      "UUID v4",                    "#4f46e5"),
        ("full_name",         "Title Case string",           "#0f172a"),
        ("emails",            "list[str] · lowercase",       "#0f172a"),
        ("phones",            "list[str] · E.164",           "#0f172a"),
        ("location",          "city / region / country",     "#0f172a"),
        ("links",             "linkedin / github / other",   "#0f172a"),
        ("headline",          "job title string",            "#0f172a"),
        ("years_experience",  "float | null",                "#0f172a"),
        ("skills",            "list[{name, conf, src}]",     "#0f172a"),
        ("experience",        "float (years) | null",        "#0f172a"),
        ("education",         "list[{inst, degree, yr}]",    "#0f172a"),
        ("provenance",        "list[{field, src, method}]",  "#0f172a"),
        ("overall_confidence","float 0-100  (confidence %)", "#16a34a"),
    ]

    schema_rows = []
    for fname, fmt, hex_c in schema_fields:
        schema_rows.append([
            p(fname, PS("FN", fontSize=6, textColor=colors.HexColor(hex_c),
                        fontName="Courier", leading=8)),
            p(fmt,   PS("FV", fontSize=6, textColor=SLATE, fontName="Helvetica", leading=8)),
        ])

    schema_tbl = Table(schema_rows, colWidths=[COL1*0.55, COL1*0.45])
    schema_tbl.setStyle(TableStyle(GRID_STYLE + [
        ("BACKGROUND", (0,-1),(-1,-1), colors.HexColor("#f0fdf4")),
    ]))

    # ── § 3  FORMATS ─────────────────────────────────────────────────────────
    fmt_data = [
        ["Field",   "Format",                     "Example Transform"],
        ["Phone",   "E.164 (+countrycode)",        "9042298635 → +919042298635"],
        ["Email",   "RFC-5321 lowercase",          "JOHN@X.COM → john@x.com"],
        ["Date",    "YYYY-MM (ISO 8601)",           "Jan 2020 → 2020-01"],
        ["Name",    "Title Case",                  "JOHN DOE → John Doe"],
        ["Skills",  "Canonical keyword map",       "reactjs / React.js → React"],
        ["Degree",  "Full expansion",              "B.Tech → Bachelor of Technology"],
        ["Company", "Strip legal suffixes",        "Acme Inc. → Acme"],
    ]
    fmt_tbl = Table(
        [[p(cell, PS("FH", fontSize=6, fontName="Helvetica-Bold" if i==0 else "Helvetica",
                     textColor=WHITE if i==0 else (INDIGO if j==0 else NAVY), leading=8))
          for j, cell in enumerate(row)]
         for i, row in enumerate(fmt_data)],
        colWidths=[COL1*0.18, COL1*0.38, COL1*0.44])
    fmt_tbl.setStyle(TableStyle(GRID_STYLE + [
        ("BACKGROUND", (0,0),(-1,0), INDIGO),
    ]))

    # ── § 4  MERGE ───────────────────────────────────────────────────────────
    merge_items = [
        bp("<b>Match Keys (priority):</b>  ① Exact email  ② Exact phone (E.164)  ③ Name fuzzy ≥ 85% (RapidFuzz)"),
        bp("<b>Winner:</b>  Resume > CSV  (structured resume data preferred)"),
        bp("<b>Field-level:</b>  highest confidence score per field; missing fields backfilled from lower-priority source"),
        bp("<b>Scope:</b>  within-batch + cross-upload (stateless; no session persistence)"),
    ]

    # ── § 5  CONFIDENCE ──────────────────────────────────────────────────────
    conf_data = [
        ["Algorithm",              "Weight", "What It Measures"],
        ["Regex Format Check",     "30 %",   "E.164, email RFC, ISO date compliance"],
        ["Jaccard Similarity",     "25 %",   "Field value token-set overlap"],
        ["RapidFuzz Fuzzy Match",  "25 %",   "Name / title Levenshtein distance"],
        ["Weighted Heuristic",     "10 %",   "Source reliability (resume > csv)"],
        ["Rule-Based Priority",    "10 %",   "Missing / inferred field penalty −5 pts each"],
    ]
    conf_tbl = Table(
        [[p(cell, PS("CH", fontSize=6, fontName="Helvetica-Bold" if i==0 else "Helvetica",
                     textColor=WHITE if i==0 else (NAVY if j==0 else SLATE), leading=8))
          for j, cell in enumerate(row)]
         for i, row in enumerate(conf_data)],
        colWidths=[COL2*0.36, COL2*0.12, COL2*0.52])
    conf_tbl.setStyle(TableStyle(GRID_STYLE + [
        ("BACKGROUND", (0,0),(-1,0), VIOLET),
    ]))

    # ── § 6  OUTPUT CONFIG ───────────────────────────────────────────────────
    proj_items = [
        bp("<b>Fields:</b>  list of canonical keys to include → renamed output keys"),
        bp("<b>on_missing:</b>  null | skip | default_value  (per-field fallback)"),
        bp("<b>Validation:</b>  required fields checked; failures → projection_errors[]"),
        bp("<b>Response:</b>  candidates[] (canonical) + projected_candidates[] (custom)"),
        bp("<b>Endpoint:</b>  POST /api/upload  accepts optional <i>output_config</i> form field (JSON)"),
    ]

    # ── § 7  EDGE CASES ──────────────────────────────────────────────────────
    edge_data = [
        ["#", "Edge Case",                          "Handling",                        "Trade-off"],
        ["1", "Duplicate candidates across uploads", "RapidFuzz name+email/phone match; winner=higher confidence",
              "No cross-session dedup (stateless)"],
        ["2", "Both email & phone missing",          "Emit candidate; mark MISSING; confidence −20 pts",
              "Uncontactable candidate still included"],
        ["3", "Experience packed in edu column\n"
              "e.g. \"Exp: 7 Years\"",
              "Regex scan ALL raw field values;\nextract float; fallback to date-span calc",
              "Non-standard phrasing may miss"],
        ["4", "Malformed CSV encoding (latin-1, cp1252)",
              "Auto-detect encoding; fallback UTF-8 with replace",
              "Exotic encodings may produce mojibake"],
        ["5", "PDF with no section headers\n(unstructured resume)",
              "Full-text fallback; regex extract contact;\nskill keyword scan",
              "Experience/edu fields empty"],
    ]
    edge_tbl = Table(
        [[p(cell, PS("EC", fontSize=5.8, fontName="Helvetica-Bold" if i==0 else "Helvetica",
                     textColor=WHITE if i==0 else (INDIGO if j==0 else NAVY), leading=8,
                     alignment=TA_LEFT))
          for j, cell in enumerate(row)]
         for i, row in enumerate(edge_data)],
        colWidths=[COL2*0.04, COL2*0.22, COL2*0.42, COL2*0.32])
    edge_tbl.setStyle(TableStyle(GRID_STYLE + [
        ("BACKGROUND", (0,0),(-1,0), NAVY),
        ("VALIGN",     (0,0),(-1,-1), "TOP"),
    ]))

    # ── TWO-COLUMN LAYOUT ────────────────────────────────────────────────────
    left_col = (
        [h2("② Canonical Output Schema  (13 fields)"),
         small("All API responses return exactly these fields — no internal audit fields exposed:"),
         schema_tbl,
         Spacer(1, 3*mm),
         h2("③ Normalized Formats"),
         fmt_tbl,
         Spacer(1, 3*mm),
         h2("④ Merge / Conflict-Resolution Policy")]
        + merge_items
    )

    right_col = (
        [h2("⑤ Hybrid Confidence Engine"),
         small("Score = weighted blend of 5 algorithms (0–100). Per-field breakdown returned in API response."),
         conf_tbl,
         Spacer(1, 3*mm),
         h2("⑥ Custom Output Config  (Projection + Validation")]
        + proj_items +
        [Spacer(1, 3*mm),
         h2("⑦ Edge Cases  (3–5 handled deliberately)"),
         edge_tbl]
    )

    max_len = max(len(left_col), len(right_col))
    left_col  += [Spacer(1, 1)] * (max_len - len(left_col))
    right_col += [Spacer(1, 1)] * (max_len - len(right_col))

    grid = Table(
        [[lc, Spacer(GAP, 1), rc] for lc, rc in zip(left_col, right_col)],
        colWidths=[COL1, GAP, COL2])
    grid.setStyle(TableStyle([
        ("VALIGN",       (0,0),(-1,-1), "TOP"),
        ("LEFTPADDING",  (0,0),(-1,-1),  0),
        ("RIGHTPADDING", (0,0),(-1,-1),  0),
        ("TOPPADDING",   (0,0),(-1,-1),  0),
        ("BOTTOMPADDING",(0,0),(-1,-1),  0),
    ]))
    story.append(grid)

    # ── FOOTER ───────────────────────────────────────────────────────────────
    story += [
        Spacer(1, 4*mm),
        HRFlowable(width="100%", thickness=0.5, color=LIGHT),
        Spacer(1, 1.5*mm),
        p("<b><font color='#4f46e5'>TransFlow v2.0</font></b>  ·  "
          "FastAPI 0.115 · React 18 · Python 3.11 · RapidFuzz · pdfplumber · pandas  ·  "
          "Endpoints: POST /api/upload  |  /api/upload-resume  |  /api/upload-combined  ·  "
          "UI: http://localhost:5173  ·  API: http://localhost:8000", FOOT),
    ]

    doc.build(story)
    print(f"PDF generated: {OUT_PATH}")
    return OUT_PATH


if __name__ == "__main__":
    build()
