"""Generate a sample (fictional) Form 16 PDF for demos and tests.

Usage: python scripts/make_sample_form16.py [output.pdf] [--scan]
--scan also writes a PNG image of the form, to exercise the OCR path.
"""
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

LINES = [
    ("FORM NO. 16", True),
    ("[See rule 31(1)(a)]", False),
    ("Certificate under section 203 of the Income-tax Act, 1961 for tax deducted at source on salary", False),
    ("PART A", True),
    ("Name and address of the Employer: Acme Technologies Pvt Ltd, Sector 62, Noida", False),
    ("Name and address of the Employee: Rahul Sharma, Greater Noida", False),
    ("PAN of the Deductor: AAACA1234K      TAN of the Deductor: DELA12345F", False),
    ("PAN of the Employee: ABCPS1234R", False),
    ("Assessment Year: 2026-27       Period with the Employer: 01-04-2025 to 31-03-2026", False),
    ("Total amount of tax deducted (Rs.)                                    1,20,000", False),
    ("PART B (Annexure) - Details of Salary Paid and any other income and tax deducted", True),
    ("1. Gross Salary", False),
    ("(a) Salary as per provisions contained in section 17(1)                 14,50,000.00", False),
    ("(b) Value of perquisites under section 17(2)                               0.00", False),
    ("(d) Total                                                               14,50,000.00", False),
    ("2. Less: Allowances to the extent exempt under section 10", False),
    ("(e) House rent allowance under section 10(13A)                          1,20,000.00", False),
    ("(j) Total amount of exemption claimed under section 10                  1,20,000.00", False),
    ("4. Less: Deductions under section 16", False),
    ("(a) Standard deduction under section 16(ia)                               50,000.00", False),
    ("(c) Tax on employment under section 16(iii)                                2,400.00", False),
    ("7. Add: Any other income reported by the employee", False),
    ("(a) Income (or admissible loss) from house property reported by employee    0.00", False),
    ("(b) Income under the head Other Sources offered for TDS                   8,000.00", False),
    ("10. Deductions under Chapter VI-A", False),
    ("(a) Deduction in respect of life insurance premia, contributions to provident fund etc. under section 80C   1,50,000.00", False),
    ("(d) Deduction in respect of contribution by taxpayer to pension scheme under section 80CCD(1B)   50,000.00", False),
    ("(e) Deduction in respect of contribution by Employer to pension scheme under section 80CCD(2)   0.00", False),
    ("(f) Deduction in respect of health insurance premia under section 80D       25,000.00", False),
    ("(i) Deduction in respect of interest on deposits in savings account under section 80TTA   8,000.00", False),
    ("19. Net tax payable (17-18)                                             1,20,000.00", False),
    ("Verification: I, the undersigned, certify that the information given above is true and correct.", False),
]


def make_pdf(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    _, height = A4
    y = height - 50
    for text, bold in LINES:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11 if bold else 8.5)
        c.drawString(36, y, text)
        y -= 20 if bold else 16
    c.save()


def make_png(path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (2100, 1500), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 26)
    except OSError:
        font = ImageFont.load_default(size=26)
    y = 30
    for text, _ in LINES:
        draw.text((30, y), text, fill="black", font=font)
        y += 44
    img.save(path)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "sample_form16.pdf")
    make_pdf(out)
    print(f"wrote {out}")
    if "--scan" in sys.argv:
        png = out.with_suffix(".png")
        make_png(png)
        print(f"wrote {png}")
