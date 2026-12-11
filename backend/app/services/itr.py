"""Draft ITR-1 (Sahaj) generator.

Produces a JSON draft laid out like the ITR-1 sections (personal info, income,
deductions, tax computation, taxes paid, refund). It is a review aid to make
filing on the e-filing portal quicker; it is NOT the official CBDT upload schema
and must be checked before filing.
"""
from datetime import datetime, timezone

from ..schemas import Form16Data
from .tax_calc import compare_regimes, compute_regime

ITR1_INCOME_LIMIT = 5_000_000


def eligibility(data: Form16Data, gross_total_income: float) -> list[str]:
    issues = []
    if gross_total_income > ITR1_INCOME_LIMIT:
        issues.append("Total income is above Rs 50 lakh, so ITR-1 can't be used - file ITR-2 instead.")
    if data.home_loan_interest > 200_000:
        issues.append("House property loss above Rs 2 lakh may need ITR-2.")
    return issues


def build_itr1_draft(data: Form16Data, regime: str | None = None, age: int | None = None,
                     name: str | None = None) -> dict:
    comparison = compare_regimes(data, age)
    regime = regime or comparison["recommended_regime"]
    r = compute_regime(data, regime, age)

    return {
        "form": "ITR-1 (Sahaj)",
        "status": "DRAFT - review every figure before filing on incometax.gov.in",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "assessment_year": comparison["assessment_year"],
        "financial_year": comparison["financial_year"],
        "eligibility_warnings": eligibility(data, r.gross_total_income),
        "PersonalInfo": {
            "Name": data.employee_name or name,
            "PAN": data.employee_pan,
            "OptingNewTaxRegime": regime == "new",
        },
        "EmployerInfo": {"Name": data.employer_name, "TAN": data.employer_tan},
        "IncomeDeductions": {
            "GrossSalary": r.gross_salary,
            "AllwncExemptUs10": r.exempt_allowances,
            "NetSalary": r.gross_salary - r.exempt_allowances,
            "DeductionUs16ia": r.standard_deduction,
            "ProfessionalTaxUs16iii": r.professional_tax,
            "IncomeFromSal": r.income_from_salary,
            "TotalIncomeOfHP": r.house_property,
            "IncomeOthSrc": r.other_income,
            "GrossTotIncome": r.gross_total_income,
            "UsrDeductUndChapVIA": {
                "Section80C": r.deductions.get("80C", 0),
                "Section80CCDEmployeeOrSE": 0,
                "Section80CCD1B": r.deductions.get("80CCD(1B)", 0),
                "Section80CCDEmployer": r.deductions.get("80CCD(2)", 0),
                "Section80D": r.deductions.get("80D", 0),
                "Section80TTA": r.deductions.get("80TTA", 0),
                "Others": r.deductions.get("Other", 0),
                "TotalChapVIADeductions": r.total_deductions,
            },
            "TotalIncome": r.taxable_income,
        },
        "ITR1_TaxComputation": {
            "TotalTaxPayable": r.tax_on_income,
            "Rebate87A": r.rebate_87a,
            "Surcharge": r.surcharge,
            "EducationCess": r.cess,
            "GrossTaxLiability": r.total_tax,
            "NetTaxLiability": r.total_tax,
        },
        "TaxPaid": {"TDSonSalary": r.tds, "TotalTaxesPaid": r.tds},
        "Refund": {
            "RefundDue": max(0.0, r.refund_or_payable),
            "BalTaxPayable": max(0.0, -r.refund_or_payable),
        },
        "RegimeComparison": {
            "old_regime_tax": comparison["old"]["total_tax"],
            "new_regime_tax": comparison["new"]["total_tax"],
            "recommended": comparison["recommended_regime"],
        },
    }
