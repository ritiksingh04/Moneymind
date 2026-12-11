import importlib.util
import shutil
from pathlib import Path

import pytest

from app.services.form16 import extract_form16, parse_form16

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sample", ROOT / "scripts" / "make_sample_form16.py")
sample = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sample)

EXPECTED = {
    "gross_salary": 1_450_000,
    "exempt_allowances": 120_000,
    "professional_tax": 2_400,
    "other_income": 8_000,
    "deduction_80c": 150_000,
    "deduction_80ccd_1b": 50_000,
    "deduction_80d": 25_000,
    "deduction_80tta": 8_000,
    "tds": 120_000,
    "employee_pan": "ABCPS1234R",
    "employer_tan": "DELA12345F",
    "assessment_year": "2026-27",
    "employer_name": "Acme Technologies Pvt Ltd",
    "employee_name": "Rahul Sharma",
}


def _check(fields):
    for key, value in EXPECTED.items():
        assert fields.get(key) == value, key


def test_digital_pdf(tmp_path):
    pdf = tmp_path / "f16.pdf"
    sample.make_pdf(pdf)
    result = extract_form16(pdf.read_bytes(), "f16.pdf")
    assert result.method == "text"
    _check(result.fields)


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")
def test_scanned_image_ocr(tmp_path):
    png = tmp_path / "f16.png"
    sample.make_png(png)
    result = extract_form16(png.read_bytes(), "f16.png")
    assert result.method == "ocr"
    _check(result.fields)


def test_value_on_next_line():
    text = "Gross Salary\n12,00,000\nTax deducted at source\n85,000"
    fields = parse_form16(text)
    assert fields["gross_salary"] == 1_200_000
    assert fields["tds"] == 85_000


def test_section_numbers_are_not_amounts():
    fields = parse_form16("Deduction under section 80C\nDeduction under section 80D 15,000")
    assert "deduction_80c" not in fields
    assert fields["deduction_80d"] == 15_000
