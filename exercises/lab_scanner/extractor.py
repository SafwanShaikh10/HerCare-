import os
try:
    import cv2
except ModuleNotFoundError:
    cv2 = None
    print("⚠️ cv2 (opencv-python) not installed; install via: pip install opencv-python")

import re

try:
    import pandas as pd
except ModuleNotFoundError:
    pd = None
    print("⚠️ pandas not installed; install via: pip install pandas")

import easyocr
from rapidfuzz import fuzz

# -------------------------------
# INIT OCR
# -------------------------------
ocr = easyocr.Reader(['en'], gpu=False)

# -------------------------------
# REFERENCE RANGES & INTERPRETATION (HerCare+ Enhanced)
# -------------------------------
REFERENCE_DATA = {
    "WBC": {
        "range": (3000, 12000), "unit": "cells/cumm",
        "low_msg": "Weak immunity, infections risk",
        "high_msg": "Infection, inflammation, stress",
        "aliases": ["WBC", "White Blood Cell", "Total Leucocyte Count"]
    },
    "Neutrophils": {
        "range": (40, 75), "unit": "%",
        "low_msg": "Viral infection, immune suppression",
        "high_msg": "Bacterial infection, stress",
        "aliases": ["Neutrophils", "Polymorphs"]
    },
    "Lymphocytes": {
        "range": (20, 45), "unit": "%",
        "low_msg": "Weak immune response",
        "high_msg": "Viral infections, chronic inflammation",
        "aliases": ["Lymphocytes"]
    },
    "Eosinophils": {
        "range": (1, 6), "unit": "%",
        "low_msg": "Usually not significant",
        "high_msg": "Allergies, asthma, parasites",
        "aliases": ["Eosinophils"]
    },
    "Monocytes": {
        "range": (1, 5), "unit": "%",
        "low_msg": "Rarely significant",
        "high_msg": "Chronic infection, inflammation",
        "aliases": ["Monocytes"]
    },
    "Basophils": {
        "range": (0, 2), "unit": "%",
        "low_msg": "Not clinically significant",
        "high_msg": "Allergies, inflammation",
        "aliases": ["Basophils"]
    },
    "Absolute Lymphocyte Count (ALC)": {
        "range": (1500, 3500), "unit": "cells/cumm",
        "low_msg": "Weak immunity",
        "high_msg": "Infection or immune disorders",
        "aliases": ["ALC", "Absolute Lymphocyte Count"]
    },
    "NLR": {
        "range": (0.8, 3.4), "unit": "",
        "low_msg": "Less inflammation",
        "high_msg": "Inflammation, stress, infection",
        "aliases": ["NLR", "NL Ratio", "Neutrophil-Lymphocyte Ratio"]
    },
    "RBC Count": {
        "female": (3.8, 5.4), "male": (4.2, 5.8), "unit": "mil/cumm",
        "low_msg": "Anemia, fatigue",
        "high_msg": "Dehydration, lung issues",
        "aliases": ["RBC Count", "Red Blood Cell Count"]
    },
    "Hemoglobin": {
        "female": (11.5, 16), "male": (13, 17), "unit": "gm%",
        "low_msg": "Anemia, weakness",
        "high_msg": "Dehydration, high altitude",
        "aliases": ["Hemoglobin", "Hb"]
    },
    "Hematocrit (PCV)": {
        "range": (38, 50), "unit": "%", # Default to female
        "low_msg": "Anemia",
        "high_msg": "Dehydration",
        "aliases": ["Hematocrit", "PCV"]
    },
    "MCV": {
        "range": (77, 100), "unit": "fL",
        "low_msg": "Iron deficiency anemia",
        "high_msg": "Vitamin B12 deficiency",
        "aliases": ["MCV", "Mean Corpuscular Volume"]
    },
    "MCH": {
        "range": (26, 34), "unit": "pg",
        "low_msg": "Iron deficiency",
        "high_msg": "Macrocytic anemia",
        "aliases": ["MCH", "Mean Corpuscular Hemoglobin"]
    },
    "MCHC": {
        "range": (30, 37), "unit": "gm/dL",
        "low_msg": "Anemia",
        "high_msg": "Rare, possible cell disorders",
        "aliases": ["MCHC"]
    },
    "RDW": {
        "range": (11.5, 14.5), "unit": "%",
        "low_msg": "Usually normal",
        "high_msg": "Mixed anemia types",
        "aliases": ["RDW"]
    },
    "Platelet Count": {
        "range": (1.4, 4.5), "unit": "Lakhs/cumm",
        "low_msg": "Bleeding risk",
        "high_msg": "Clotting risk, inflammation",
        "aliases": ["Platelet Count", "Platelets"]
    },
    "MPV": {
        "range": (9.3, 12.4), "unit": "fL",
        "low_msg": "Reduced platelet production",
        "high_msg": "Active platelet production",
        "aliases": ["MPV", "Mean Platelet Volume"]
    },
    "CRP": {
        "range": (0, 10), "unit": "mg/L",
        "low_msg": "Normal",
        "high_msg": "Inflammation, infection",
        "aliases": ["CRP", "C-Reactive Protein"]
    },
    "AMH": {
        "is_custom": True, "unit": "ng/mL",
        "aliases": ["AMH", "Anti Mullerian Hormone"]
    },
    "Random Plasma Glucose": {
        "range": (60, 140), "unit": "mg/dL",
        "low_msg": "Hypoglycemia",
        "high_msg": "Diabetes risk",
        "aliases": ["Random Plasma Glucose", "Glucose"]
    },
    "Bilirubin (Direct)": {
        "range": (0.1, 0.4), "unit": "mg/dL",
        "high_msg": "Liver issues",
        "aliases": ["Bilirubin (Direct)"]
    },
    "Bilirubin (Indirect)": {
        "range": (0.2, 0.6), "unit": "mg/dL",
        "high_msg": "Liver or blood disorders",
        "aliases": ["Bilirubin (Indirect)"]
    },
    "Bilirubin (Total)": {
        "range": (0.2, 1.3), "unit": "mg/dL",
        "high_msg": "Jaundice, liver disease",
        "aliases": ["Bilirubin (Total)"]
    },
    "Total Protein": {
        "range": (6.3, 8.2), "unit": "gm%",
        "low_msg": "Malnutrition",
        "high_msg": "Inflammation",
        "aliases": ["Total Protein"]
    },
    "Albumin": {
        "range": (3.5, 5.0), "unit": "gm%",
        "low_msg": "Liver/kidney issue",
        "high_msg": "Dehydration",
        "aliases": ["Albumin"]
    },
    "Globulin": {
        "range": (1.5, 3.0), "unit": "gm%",
        "low_msg": "Weak immunity",
        "high_msg": "Chronic infection",
        "aliases": ["Globulin"]
    },
    "A/G Ratio": {
        "range": (1.1, 2.3), "unit": "",
        "low_msg": "Liver disease",
        "high_msg": "Dehydration",
        "aliases": ["A/G Ratio"]
    },
    "AST (SGOT)": {
        "female": (14, 36), "male": (17, 59), "unit": "IU/L",
        "high_msg": "Liver damage",
        "aliases": ["AST", "SGOT"]
    },
    "ALT (SGPT)": {
        "female": (9, 52), "male": (21, 72), "unit": "IU/L",
        "high_msg": "Liver damage",
        "aliases": ["ALT", "SGPT"]
    },
    "Alkaline Phosphatase": {
        "range": (38, 126), "unit": "IU/L",
        "high_msg": "Liver/bone disorders",
        "aliases": ["Alkaline Phosphatase"]
    }
}

KNOWN_PARAMETERS = {k: v["aliases"] for k, v in REFERENCE_DATA.items()}
# Add a few extras that were in the original list but might not be in REFERENCE_DATA explicitly
KNOWN_PARAMETERS.update({
    "LH": ["LH", "Luteinizing Hormone"],
    "FSH": ["FSH", "Follicle Stimulating Hormone"]
})

# -------------------------------
# IMAGE PREPROCESSING
# -------------------------------
def preprocess_image(image_path):
    if cv2 is None:
        raise ImportError("cv2 is required for image preprocessing. Install opencv-python.")

    img = cv2.imread(image_path)

    if img is None:
        raise ValueError("Image not found. Check path!")

    # Light upscaling to improve OCR precision of small decimal points
    h, w = img.shape[:2]
    if w < 1200:
        scale = 1200 / w
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    # Mild sharpening only — do NOT binarize, as it destroys decimal points
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 1))
    img = cv2.GaussianBlur(img, (1, 1), 0)

    return img

# -------------------------------
# OCR EXTRACTION
# -------------------------------
def extract_text(image):
    global ocr

    try:
        raw_result = ocr.readtext(image, detail=1)
    except Exception as e:
        print("\u26a0\ufe0f OCR extraction failed:", e)
        return []

    blocks = []
    for bbox, text, prob in raw_result:
        y_center = sum(p[1] for p in bbox) / 4.0
        y_height = max(p[1] for p in bbox) - min(p[1] for p in bbox)
        x_min = min(p[0] for p in bbox)
        x_max = max(p[0] for p in bbox)
        blocks.append({'text': text, 'y': y_center, 'x': x_min,
                       'x_max': x_max, 'height': max(y_height, 8)})

    # Sort by vertical position
    blocks.sort(key=lambda b: b['y'])

    lines = []
    if not blocks:
        return lines

    current_line = [blocks[0]]
    for block in blocks[1:]:
        # Threshold: within one character-height of the current line's Y center
        y_tol = max(b['height'] for b in current_line) * 0.75
        if abs(block['y'] - current_line[0]['y']) <= y_tol:
            current_line.append(block)
        else:
            current_line.sort(key=lambda b: b['x'])
            # Split the line at large X gaps (column boundaries)
            col_lines = _split_by_column(current_line)
            lines.extend(col_lines)
            current_line = [block]

    if current_line:
        current_line.sort(key=lambda b: b['x'])
        col_lines = _split_by_column(current_line)
        lines.extend(col_lines)

    return lines


def _split_by_column(blocks):
    """Split a row of blocks into separate column strings at large X gaps."""
    if not blocks:
        return []

    # Compute median block width to estimate a reasonable gap threshold
    widths = [b['x_max'] - b['x'] for b in blocks]
    median_w = sorted(widths)[len(widths) // 2] if widths else 20
    gap_threshold = max(median_w * 3, 60)  # at least 60px gap = new column

    cols = []
    current = [blocks[0]]
    for block in blocks[1:]:
        gap = block['x'] - current[-1]['x_max']
        if gap > gap_threshold:
            cols.append(" ".join(b['text'] for b in current))
            current = [block]
        else:
            current.append(block)
    if current:
        cols.append(" ".join(b['text'] for b in current))
    return cols

# -------------------------------
# PARAMETER MATCHING (FUZZY)
# -------------------------------
def match_parameter(text):
    # Only scan the first 8 words so descriptive sentences at the end of lines
    # (from merged reference columns) don't interfere
    first_words = " ".join(text.split()[:8])

    for param, keywords in KNOWN_PARAMETERS.items():
        for key in keywords:
            if fuzz.partial_ratio(first_words.lower(), key.lower()) > 85:
                return param
    return None

# -------------------------------
# VALUE EXTRACTION
# -------------------------------
# Clinical units commonly seen in lab reports
_UNITS = (
    r"ng/[mM][lL]", r"mg/?%", r"mg/[dD][lL]", r"g/[dD][lL]", r"gm?%",
    r"[mIU]+/[mM][lL]", r"[Uu]/[lL]", r"[Ii][Uu]/[lL]", r"[mM][Ee][Qq]/[lL]",
    r"mmol/[lL]", r"pg", r"%", r"[Ll]akhs/[Cc]umm"
)
_UNIT_PATTERN = "|".join(_UNITS)
_VALUE_RE = re.compile(
    r"(?<![\d.])"               # not preceded by digit/dot
    r"(\d+\.\d+)"              # prefer decimal  e.g. 8.64
    r"\s*(?:" + _UNIT_PATTERN + r")",
    re.IGNORECASE
)
_PLAIN_RE = re.compile(
    r"(?<![\d.])"               # not preceded by digit/dot
    r"(\d+(?:\.\d+)?)"         # integer or decimal
    r"(?![\d./])",              # not followed by digit/slash/dot
    re.IGNORECASE
)

def extract_value(text):
    if text is None:
        return None

    # Remove reference ranges so we can still extract the main value.
    # Examples:
    #   "3000-12000" / "40-75 %" / "0.8-3.4" / "1.4 to 4.5"
    cleaned = re.sub(
        r"\d+\.?\d*\s*(?:-\s*|–\s*|\bto\b\s*|\bTO\b\s*)\s*\d+\.?\d*",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    # 1st preference: number immediately before a known clinical unit
    m = _VALUE_RE.search(cleaned)
    if m:
        return float(m.group(1))

    # 2nd preference: any standalone numeric token (no unit required)
    m = _PLAIN_RE.search(cleaned)
    return float(m.group(1)) if m else None

# -------------------------------
# INTERPRETATION ENGINE
# -------------------------------
def _detect_gender(lines):
    # Check for gender-related keywords in the OCR results
    text = " ".join(lines).upper()
    if "FEMALE" in text or " WOMAN" in text:
        return "female"
    if " MALE" in text or " MAN" in text:
        return "male"
    return "female" # Default for HerCare+

def interpret_value(name, value, gender="female"):
    if name not in REFERENCE_DATA:
        return "Unknown", "Range not defined"

    data = REFERENCE_DATA[name]
    
    # Handle AMH separately (complex multi-stage range)
    if name == "AMH":
        if value <= 0.29: return "Very Low", "Low ovarian reserve"
        if value <= 2.19: return "Low", "Low ovarian reserve"
        if value <= 3.99: return "Satisfactory", "Normal"
        if value <= 6.80: return "Optimal", "Normal"
        return "High", "PCOS indication 🚨"

    # Handle gender-specific ranges
    if "female" in data and "male" in data:
        low, high = data[gender]
    elif "range" in data:
        low, high = data["range"]
    else:
        return "Normal", "Normal"

    if value < low:
        return "Low", data.get("low_msg", "Low")
    if value > high:
        return "High", data.get("high_msg", "High")
    
    return "Normal", "Normal"

# -------------------------------
# PARAMETER NAME HELPERS
# -------------------------------
_NOISE_PREFIXES = (
    "[",  # bracketed noise like "[Impedance]" in OCR
)
_NOISE_CONTAINS = (
    "HAEMATOLOGY",
    "COMPLETE BLOOD COUNT",
    "DIFF COUNTS",
    "RBC INDICES",
    "AUTO-CALCULATION",
    "Auto-Calculation",
    "FLOW CYTOMETRY",
    "[FLOW CYTOMETRY",
    "TEST PARAMETER RESULT",
    "BIOLOGICAL",
    "REFERENCE INTERVAL",
    "SAMPLE",
    "SEROLOGY",
)
_EXCLUDE_EXACT = {"Bld", "Bld.", "Male:13-17", "Female: 11.5-16"}

def _normalize_param_name(name: str) -> str:
    name = name.strip()
    name = name.replace("/", " ")
    name = re.sub(r"[\[\]\(\)\{\}]", " ", name)
    name = re.sub(r"[:;]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name

def _candidate_param_from_line(line: str):
    """
    For "new" (unknown) parameters, try to infer a stable parameter name.
    We avoid numeric-only lines and skip obvious headings/noise.
    """
    if line is None:
        return None

    s = line.strip()
    if not s:
        return None
    if s in _EXCLUDE_EXACT:
        return None
    if s.lower().startswith("upto"):
        return None
    if s.startswith(_NOISE_PREFIXES):
        return None

    upper = s.upper()
    if any(tok.upper() in upper for tok in _NOISE_CONTAINS):
        return None

    # Must contain at least one letter; numeric-only lines are not param names.
    if not any(ch.isalpha() for ch in s):
        return None

    # If the line has digits, take the part before the first digit.
    m = re.search(r"\d", s)
    if m:
        prefix = s[:m.start()]
    else:
        prefix = s

    prefix = _normalize_param_name(prefix)
    words = prefix.split()
    if not words:
        return None

    # Keep it concise (e.g. "NLR (NL Ratio)" => "NLR NL Ratio")
    return " ".join(words[:4])

def _update_main_csv(extracted: dict, new_params: dict):
    """
    Writes/updates `data/main.csv` in matrix form:
      Header row: parameters (dynamic)
      1st column: serial number
      Each run appends one row; new params become new columns.
    """
    if pd is None:
        raise ImportError("pandas is required for storage. Install via: pip install pandas")

    os.makedirs("data", exist_ok=True)
    file = "data/main.csv"

    incoming = {}
    # Preserve insertion order: known parameters first, then newly inferred ones.
    for k, v in extracted.items():
        incoming[k] = v
    for k, v in new_params.items():
        if k not in incoming:
            incoming[k] = v

    # If there's no existing file, create the matrix from scratch.
    if not os.path.exists(file):
        cols = ["S.No"] + list(incoming.keys())
        row = {"S.No": 1}
        for k in incoming.keys():
            row[k] = incoming.get(k, "")
        df = pd.DataFrame([row], columns=cols)
        df.to_csv(file, index=False)
        return

    # Detect legacy format (two columns without "S.No" header).
    # Current requirement is strictly "header row = parameters, first column S.No".
    with open(file, "r", encoding="utf-8") as f:
        first_line = f.readline().strip()

    first_field = first_line.split(",")[0].strip() if first_line else ""
    if first_field != "S.No":
        # Convert legacy "param,value" lines into a matrix, using 1 serial per legacy row.
        params_in_order = []
        legacy_rows = []
        with open(file, "r", encoding="utf-8") as f:
            for raw in f:
                raw = raw.strip()
                if not raw:
                    continue
                parts = [p.strip() for p in raw.split(",", 1)]
                if len(parts) != 2:
                    continue
                p, v = parts
                if p not in params_in_order:
                    params_in_order.append(p)
                legacy_rows.append((p, v))

        cols = ["S.No"] + params_in_order
        df = pd.DataFrame(columns=cols)
        for idx, (p, v) in enumerate(legacy_rows, start=1):
            row = {"S.No": idx, p: v}
            df = pd.concat([df, pd.DataFrame([row], columns=cols)], ignore_index=True)
        df.to_csv(file, index=False)

    df = pd.read_csv(file)
    if "S.No" not in df.columns:
        # Safety: if conversion above didn't work, overwrite to a minimal valid matrix.
        cols = ["S.No"] + list(incoming.keys())
        row = {"S.No": 1}
        for k in incoming.keys():
            row[k] = incoming.get(k, "")
        pd.DataFrame([row], columns=cols).to_csv(file, index=False)
        return

    existing_params = [c for c in df.columns if c != "S.No"]
    new_columns = [p for p in incoming.keys() if p not in existing_params]
    for col in new_columns:
        df[col] = ""
    if "S.No" in df.columns:
        df["S.No"] = pd.to_numeric(df["S.No"], errors="coerce")
    next_serial = int(df["S.No"].max()) + 1 if len(df) else 1
    if pd.isna(next_serial):
        next_serial = len(df) + 1

    row = {"S.No": next_serial}
    for col in df.columns:
        if col == "S.No":
            continue
        row[col] = incoming.get(col, "")

    df = pd.concat([df, pd.DataFrame([row], columns=df.columns)], ignore_index=True)
    df.to_csv(file, index=False)

# -------------------------------
# MAIN PIPELINE
# -------------------------------
def process_report(image_path):
    image = preprocess_image(image_path)
    lines = extract_text(image)
    
    gender = _detect_gender(lines)

    extracted_raw = {}
    new_params_raw = {}

    pending_known = None
    pending_unknown = None

    def _try_assign_unknown(value):
        nonlocal pending_unknown
        if pending_unknown and value is not None:
            if pending_unknown not in new_params_raw:
                new_params_raw[pending_unknown] = value
            pending_unknown = None

    for line in lines:
        param = match_parameter(line)
        value = extract_value(line)

        # Known parameter handling (via fuzzy keyword matching)
        if param is not None:
            if value is not None:
                if param not in extracted_raw:  # keep the first occurrence only
                    extracted_raw[param] = value
                pending_known = None
                pending_unknown = None
                continue

            if param in extracted_raw:
                cand = _candidate_param_from_line(line)
                if cand:
                    pending_unknown = cand
                pending_known = None
            else:
                pending_known = param
                pending_unknown = None
            continue

        if pending_known is not None and value is not None:
            if pending_known not in extracted_raw:
                extracted_raw[pending_known] = value
            pending_known = None
            pending_unknown = None
            continue

        if value is not None:
            _try_assign_unknown(value)
            if pending_unknown is None:
                cand = _candidate_param_from_line(line)
                if cand and cand not in new_params_raw:
                    new_params_raw[cand] = value
            continue

        if pending_unknown is None:
            if extract_value(line) is None:
                if not re.search(r"\d", line):
                    cand = _candidate_param_from_line(line)
                    if cand:
                        pending_unknown = cand

    # Post-process results into structured format with interpretation
    interpreted_known = []
    for name, val in extracted_raw.items():
        status, note = interpret_value(name, val, gender)
        interpreted_known.append({
            "name": name,
            "value": val,
            "status": status,
            "note": note,
            "is_known": True
        })

    interpreted_unrecognized = []
    for name, val in new_params_raw.items():
        interpreted_unrecognized.append({
            "name": name,
            "value": val,
            "status": "Unknown",
            "note": "Range not defined",
            "is_known": False
        })

    # Store results in the requested CSV format (legacy compatibility)
    _update_main_csv(extracted_raw, new_params_raw)
    
    return interpreted_known, interpreted_unrecognized


# -------------------------------
# RUN
# -------------------------------
if __name__ == "__main__":
    image_path = r"C:\Users\premm\OneDrive\Desktop\minpro\Screenshot 2026-03-17 135955.png"  # 🔁 change this

    extracted, new_params = process_report(image_path)

    print("\n✅ Extracted Parameters:")
    print(extracted)

    print("\n🆕 New Parameters:")
    print(new_params)