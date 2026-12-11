"""Income tax computation for salaried individuals, old vs new regime.

Rules: FY 2025-26 (AY 2026-27), Income-tax Act 1961, as amended by Finance Act 2025.
Rates and limits live in TAX_RULES so a new year only needs a new entry.

Not covered: capital gains / special-rate income, agricultural income,
business income, AMT, carry-forward of losses. The output is a draft
estimate, not tax advice.
"""
from dataclasses import asdict, dataclass, field

from ..schemas import Form16Data

TAX_RULES = {
    "2026-27": {
        "fy": "2025-26",
        "new": {
            "slabs": [(400_000, 0.0), (800_000, 0.05), (1_200_000, 0.10), (1_600_000, 0.15),
                      (2_000_000, 0.20), (2_400_000, 0.25), (None, 0.30)],
            "standard_deduction": 75_000,
            "rebate_87a_income_limit": 1_200_000,
            "rebate_87a_max": 60_000,
            "surcharge": [(5_000_000, 0.10), (10_000_000, 0.15), (20_000_000, 0.25)],
        },
        "old": {
            # basic exemption varies with age: <60, 60-79, 80+
            "slabs_by_age": {
                "below_60": [(250_000, 0.0), (500_000, 0.05), (1_000_000, 0.20), (None, 0.30)],
                "60_to_79": [(300_000, 0.0), (500_000, 0.05), (1_000_000, 0.20), (None, 0.30)],
                "80_plus": [(500_000, 0.0), (1_000_000, 0.20), (None, 0.30)],
            },
            "standard_deduction": 50_000,
            "rebate_87a_income_limit": 500_000,
            "rebate_87a_max": 12_500,
            "surcharge": [(5_000_000, 0.10), (10_000_000, 0.15), (20_000_000, 0.25), (50_000_000, 0.37)],
            "limits": {
                "professional_tax": 2_500,
                "80c": 150_000,
                "80ccd_1b": 50_000,
                "80d": 100_000,  # max possible (self + senior-citizen parents)
                "80tta": 10_000,
                "home_loan_interest": 200_000,
            },
        },
        "cess": 0.04,
    }
}
DEFAULT_AY = "2026-27"


@dataclass
class RegimeResult:
    regime: str
    gross_salary: float
    exempt_allowances: float
    standard_deduction: float
    professional_tax: float
    income_from_salary: float
    house_property: float
    other_income: float
    gross_total_income: float
    deductions: dict[str, float]
    total_deductions: float
    taxable_income: float
    tax_on_income: float
    rebate_87a: float
    surcharge: float
    cess: float
    total_tax: float
    tds: float
    refund_or_payable: float  # positive = refund due, negative = tax payable
    slab_breakdown: list[dict] = field(default_factory=list)


def _round10(x: float) -> float:
    """Sections 288A / 288B: income and tax are rounded to the nearest Rs 10."""
    return float(int((x + 5) // 10 * 10)) if x > 0 else 0.0


def _slab_tax(income: float, slabs) -> tuple[float, list[dict]]:
    tax, lower, breakdown = 0.0, 0.0, []
    for upper, rate in slabs:
        top = income if upper is None else min(income, upper)
        if top > lower:
            amount = (top - lower) * rate
            tax += amount
            breakdown.append({"from": lower, "to": upper, "rate": rate, "taxable": top - lower, "tax": round(amount, 2)})
        if upper is None or income <= upper:
            break
        lower = upper
    return tax, breakdown


def _surcharge(income: float, tax: float, slabs_fn, surcharge_slabs) -> float:
    rate, threshold = 0.0, None
    for limit, r in surcharge_slabs:
        if income > limit:
            rate, threshold = r, limit
    if not rate:
        return 0.0
    surcharge = tax * rate
    # Marginal relief: extra (tax + surcharge) over the threshold can't exceed the extra income.
    prev_rate = 0.0
    for limit, r in surcharge_slabs:
        if limit < threshold:
            prev_rate = r
    tax_at_threshold = slabs_fn(threshold) * (1 + prev_rate)
    max_total = tax_at_threshold + (income - threshold)
    if tax + surcharge > max_total:
        surcharge = max(0.0, max_total - tax)
    return surcharge


def _age_band(age: int | None) -> str:
    if age is not None and age >= 80:
        return "80_plus"
    if age is not None and age >= 60:
        return "60_to_79"
    return "below_60"


def compute_regime(data: Form16Data, regime: str, age: int | None = None, ay: str = DEFAULT_AY) -> RegimeResult:
    rules = TAX_RULES[ay]
    r = rules[regime]
    gross = max(0.0, data.gross_salary)

    if regime == "new":
        exempt = 0.0  # HRA/LTA exemptions are not available in the new regime
        prof_tax = 0.0  # 16(iii) not allowed
        house_property = 0.0  # self-occupied home loan interest not allowed
        deductions = {"80CCD(2)": max(0.0, data.deduction_80ccd_2)}
        slabs = r["slabs"]
    else:
        lim = r["limits"]
        exempt = max(0.0, data.exempt_allowances)
        prof_tax = min(max(0.0, data.professional_tax), lim["professional_tax"])
        house_property = -min(max(0.0, data.home_loan_interest), lim["home_loan_interest"])
        deductions = {
            "80C": min(max(0.0, data.deduction_80c), lim["80c"]),
            "80CCD(1B)": min(max(0.0, data.deduction_80ccd_1b), lim["80ccd_1b"]),
            "80CCD(2)": max(0.0, data.deduction_80ccd_2),
            "80D": min(max(0.0, data.deduction_80d), lim["80d"]),
            "80TTA": min(max(0.0, data.deduction_80tta), lim["80tta"], max(0.0, data.other_income)),
            "Other": max(0.0, data.other_deductions),
        }
        slabs = r["slabs_by_age"][_age_band(age)]

    std = min(r["standard_deduction"], max(0.0, gross - exempt))
    income_from_salary = max(0.0, gross - exempt - std - prof_tax)
    other_income = max(0.0, data.other_income)
    gti = max(0.0, income_from_salary + house_property + other_income)
    deductions = {k: v for k, v in deductions.items() if v > 0}
    total_ded = min(sum(deductions.values()), gti)
    taxable = _round10(gti - total_ded)

    tax, breakdown = _slab_tax(taxable, slabs)

    rebate = 0.0
    if taxable <= r["rebate_87a_income_limit"]:
        rebate = min(tax, r["rebate_87a_max"])
    elif regime == "new":
        # Marginal relief for 87A: tax can't exceed the income above the rebate limit.
        excess = taxable - r["rebate_87a_income_limit"]
        if tax > excess:
            rebate = tax - excess
    tax_after_rebate = tax - rebate

    surcharge = _surcharge(taxable, tax_after_rebate, lambda i: _slab_tax(i, slabs)[0], r["surcharge"])
    cess = (tax_after_rebate + surcharge) * rules["cess"]
    total = _round10(tax_after_rebate + surcharge + cess)
    tds = max(0.0, data.tds)

    return RegimeResult(
        regime=regime,
        gross_salary=gross,
        exempt_allowances=exempt,
        standard_deduction=std,
        professional_tax=prof_tax,
        income_from_salary=income_from_salary,
        house_property=house_property,
        other_income=other_income,
        gross_total_income=gti,
        deductions=deductions,
        total_deductions=total_ded,
        taxable_income=taxable,
        tax_on_income=round(tax, 2),
        rebate_87a=round(rebate, 2),
        surcharge=round(surcharge, 2),
        cess=round(cess, 2),
        total_tax=total,
        tds=tds,
        refund_or_payable=round(tds - total, 2),
        slab_breakdown=breakdown,
    )


def compare_regimes(data: Form16Data, age: int | None = None, ay: str = DEFAULT_AY) -> dict:
    old = compute_regime(data, "old", age, ay)
    new = compute_regime(data, "new", age, ay)
    better = "new" if new.total_tax <= old.total_tax else "old"
    savings = abs(old.total_tax - new.total_tax)
    tips = _tax_tips(data, old, new)
    return {
        "assessment_year": ay,
        "financial_year": TAX_RULES[ay]["fy"],
        "old": asdict(old),
        "new": asdict(new),
        "recommended_regime": better,
        "savings": savings,
        "tips": tips,
    }


def _tax_tips(data: Form16Data, old: RegimeResult, new: RegimeResult) -> list[str]:
    lim = TAX_RULES[DEFAULT_AY]["old"]["limits"]
    tips = []
    if old.total_tax > new.total_tax:
        tips.append("The new regime costs you less. Old-regime deductions only help if you claim enough of them.")
    else:
        gap_80c = lim["80c"] - min(data.deduction_80c, lim["80c"])
        gap_nps = lim["80ccd_1b"] - min(data.deduction_80ccd_1b, lim["80ccd_1b"])
        if gap_80c > 0:
            tips.append(f"You can still invest Rs {gap_80c:,.0f} under 80C (ELSS, PPF, EPF, life insurance) to cut old-regime tax.")
        if gap_nps > 0:
            tips.append(f"An extra Rs {gap_nps:,.0f} in NPS qualifies under 80CCD(1B), on top of 80C.")
        if data.deduction_80d == 0:
            tips.append("A health insurance premium is deductible under 80D (up to Rs 25,000 for self and family).")
    if data.tds and abs(new.refund_or_payable if new.total_tax <= old.total_tax else old.refund_or_payable) > 0:
        chosen = new if new.total_tax <= old.total_tax else old
        if chosen.refund_or_payable > 0:
            tips.append(f"Under the {chosen.regime} regime you are due a refund of about Rs {chosen.refund_or_payable:,.0f}.")
        else:
            tips.append(f"Under the {chosen.regime} regime about Rs {-chosen.refund_or_payable:,.0f} more is payable as self-assessment tax.")
    return tips
