"""Form 16 extraction: PDF/image -> text (pdfplumber, falling back to Tesseract OCR)
-> structured fields (label-anchored regular expressions).

Form 16 layouts differ between employers and TRACES versions, so every field
has several label patterns. The amount is taken from the end of the matching
line, or from the next line when the value is printed below the label.
Extracted values are always shown to the user for review before tax is computed.
"""
import io
import re
from dataclasses import dataclass

import pdfplumber
from PIL import Image, ImageOps

PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
TAN_RE = re.compile(r"\b([A-Z]{4}[0-9]{5}[A-Z])\b")
AMOUNT_RE = re.compile(r"(?<![\w.])-?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?(?![\w%])")
AY_RE = re.compile(r"assessment\s*year\s*[:\-]?\s*(\d{4})\s*[-–/]\s*(\d{2,4})", re.I)

# field -> label patterns (case-insensitive), most specific first
FIELD_PATTERNS: dict[str, list[str]] = {
    "gross_salary": [
        r"gross\s+salary.*total",
        r"^\s*\(?d\)?\s*total\b(?!.*(deduction|exemption|tax))",
        r"salary\s+as\s+per\s+provisions\s+contained\s+in\s+section\s*17\s*\(1\)",
        r"gross\s+salary",
    ],
    "exempt_allowances": [
        r"total\s+amount\s+of\s+exemption\s+claimed\s+under\s+section\s*10",
        r"allowances?\s+to\s+the\s+extent\s+exempt",
        r"exempt\s+allowances?",
    ],
    "professional_tax": [
        r"tax\s+on\s+employment",
        r"professional\s+tax",
        r"section\s*16\s*\(iii\)",
    ],
    "other_income": [
        r"income\s+under\s+the\s+head\s+other\s+sources",
        r"income\s+from\s+other\s+sources",
        r"other\s+income\s+reported",
    ],
    "home_loan_interest": [
        r"income\s*\(?or\s+admissible\s+loss\)?\s+from\s+house\s+property",
        r"interest\s+on\s+(housing|home)\s+loan",
        r"loss\s+from\s+house\s+property",
        r"section\s*24\s*\(?b\)?",
    ],
    "deduction_80ccd_1b": [r"80\s*ccd\s*\(\s*1\s*b\s*\)"],
    "deduction_80ccd_2": [r"80\s*ccd\s*\(\s*2\s*\)", r"employer'?s?\s+contribution\s+to\s+(nps|pension)"],
    "deduction_80c": [
        r"aggregate\s+(?:amount\s+)?deductible\s+under\s+section\s*80\s*c\s*,?\s*80\s*ccc",
        r"life\s+insurance\s+premia.*80\s*c\b",
        r"(?:section\s*)?80\s*c\b(?!\s*c)",
    ],
    "deduction_80d": [r"health\s+insurance\s+premia", r"(?:section\s*)?80\s*d\b(?!\s*d)"],
    "deduction_80tta": [r"80\s*tta\b", r"interest\s+on\s+(savings|deposits)\s+in\s+savings\s+account"],
    "tds": [
        r"net\s+tax\s+payable",
        r"total\s+(?:amount\s+of\s+)?tax\s+deducted",
        r"tax\s+deducted\s+at\s+source",
        r"amount\s+of\s+tax\s+deducted",
    ],
}


@dataclass
class ExtractionResult:
    method: str  # text|ocr
    fields: dict
    found: list[str]
    missing: list[str]
    text_preview: str


# ---------- text extraction ----------
def _ocr_image(img: Image.Image) -> str:
    import pytesseract

    img = ImageOps.grayscale(img)
    if max(img.size) < 2000:  # upscale small scans - Tesseract likes ~300 dpi
        scale = 2000 / max(img.size)
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    img = ImageOps.autocontrast(img)
    return pytesseract.image_to_string(img, config="--psm 6")


def extract_text(content: bytes, filename: str) -> tuple[str, str]:
    """Return (text, method). Digital PDFs are read directly; scans go through OCR."""
    name = filename.lower()
    if name.endswith(".pdf") or content[:5] == b"%PDF-":
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            text = "\n".join((page.extract_text() or "") for page in pdf.pages)
            if len(text.strip()) >= 200:
                return text, "text"
            # scanned PDF: rasterise each page and OCR it
            pages = [_ocr_image(page.to_image(resolution=300).original) for page in pdf.pages]
            return "\n".join(pages), "ocr"
    img = Image.open(io.BytesIO(content))
    return _ocr_image(img), "ocr"


# ---------- field parsing ----------
def _to_amount(token: str) -> float:
    return float(token.replace(",", ""))


def _amount_in(line: str) -> float | None:
    # drop section numbers like 17(1), 80CCD(1B), 16(ia) and serial numbers "1." / "(a)"
    cleaned = re.sub(r"\b(?:section|sec\.?|u/s)\s*\d+[a-z]*(?:\s*\(\s*\w+\s*\))*", " ", line, flags=re.I)
    cleaned = re.sub(r"\b\d+[A-Z]+\b(?:\s*\(\s*\w+\s*\))*", " ", cleaned)  # 80C, 80CCD(2)
    cleaned = re.sub(r"\(\s*\w{1,4}\s*\)", " ", cleaned)  # (1), (ia), (a)
    cleaned = re.sub(r"^\s*\d{1,2}\s*[.)]\s", " ", cleaned)  # leading serial "4. "
    cleaned = re.sub(r"\b(19|20)\d{2}\s*[-–/]\s*\d{2,4}\b", " ", cleaned)  # years like 2025-26
    matches = AMOUNT_RE.findall(cleaned)
    if not matches:
        return None
    return _to_amount(matches[-1])


def _is_bare_amount(line: str) -> bool:
    """True for a line holding only a value (e.g. '12,00,000' or 'Rs. 85,000.00'),
    not another labelled row whose amount belongs to a different field."""
    return re.fullmatch(r"\s*(?:rs\.?|inr|₹)?\s*-?[\d,]+(?:\.\d{1,2})?\s*", line, re.I) is not None


def _find_amount(lines: list[str], patterns: list[str]) -> float | None:
    for pattern in patterns:
        rx = re.compile(pattern, re.I)
        for i, line in enumerate(lines):
            if rx.search(line):
                value = _amount_in(line)
                if value is None and i + 1 < len(lines) and _is_bare_amount(lines[i + 1]):
                    value = _amount_in(lines[i + 1])
                if value is not None:
                    return value
    return None


def _labelled_id(text: str, label: str, rx: re.Pattern) -> str | None:
    m = re.search(label + r"[^\n]{0,60}?" + rx.pattern, text, re.I)
    return m.group(1) if m else None


def _name_after(text: str, label: str) -> str | None:
    m = re.search(label + r"\s*[:\-]?\s*\n?\s*([A-Z][A-Za-z.&,' ]{2,80})", text, re.I)
    if not m:
        return None
    # the address usually follows the name after a comma
    name = re.split(r",|\s{2,}|\bPAN\b|\bTAN\b|\baddress\b", m.group(1), flags=re.I)[0]
    return name.strip(" ,.") or None


def parse_form16(text: str) -> dict:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    fields: dict = {}

    for name, patterns in FIELD_PATTERNS.items():
        value = _find_amount(lines, patterns)
        if value is not None:
            fields[name] = abs(value)

    # IDs
    fields["employee_pan"] = _labelled_id(text, r"PAN\s+of\s+the\s+Employee", PAN_RE)
    fields["employer_tan"] = _labelled_id(text, r"TAN\s+of\s+the\s+(?:Deductor|Employer)", TAN_RE)
    if not fields["employer_tan"]:
        m = TAN_RE.search(text)
        fields["employer_tan"] = m.group(1) if m else None
    if not fields["employee_pan"]:
        deductor_pan = _labelled_id(text, r"PAN\s+of\s+the\s+(?:Deductor|Employer)", PAN_RE)
        pans = [p for p in PAN_RE.findall(text) if p != deductor_pan]
        fields["employee_pan"] = pans[0] if pans else None

    m = AY_RE.search(text)
    if m:
        start, end = m.group(1), m.group(2)
        fields["assessment_year"] = f"{start}-{end[-2:]}"

    fields["employer_name"] = _name_after(text, r"Name\s+(?:and\s+address\s+)?of\s+the\s+(?:Employer|Deductor)")
    fields["employee_name"] = _name_after(text, r"Name\s+(?:and\s+address\s+)?of\s+the\s+Employee")

    # sanity: house-property line in Form 16 is a loss; deductions can't exceed salary
    gross = fields.get("gross_salary")
    if gross:
        for key in ("deduction_80c", "deduction_80d", "exempt_allowances", "tds"):
            if fields.get(key) and fields[key] > gross:
                fields.pop(key)
    return {k: v for k, v in fields.items() if v not in (None, "")}


def extract_form16(content: bytes, filename: str) -> ExtractionResult:
    text, method = extract_text(content, filename)
    fields = parse_form16(text)
    wanted = ["gross_salary", "tds", "deduction_80c", "exempt_allowances", "professional_tax",
              "employee_pan", "employer_tan", "assessment_year"]
    return ExtractionResult(
        method=method,
        fields=fields,
        found=list(fields),
        missing=[k for k in wanted if k not in fields],
        text_preview=text[:1500],
    )
