import pytest

from app.schemas import Form16Data
from app.services.itr import build_itr1_draft
from app.services.tax_calc import compare_regimes, compute_regime


@pytest.mark.parametrize(
    "gross, expected",
    [
        (1_275_000, 0),        # 12L taxable after 75k std deduction -> full 87A rebate
        (1_300_000, 26_000),   # marginal relief: tax capped at income above 12L, + cess
        (1_500_000, 97_500),   # 93,750 + 4% cess
        (6_000_000, 1_552_980),  # 10% surcharge
    ],
)
def test_new_regime_salary_only(gross, expected):
    assert compute_regime(Form16Data(gross_salary=gross), "new").total_tax == expected


def test_old_regime_salary_only():
    # 12.25L taxable: 12,500 + 1,00,000 + 67,500 = 1,80,000 + 4% cess
    assert compute_regime(Form16Data(gross_salary=1_275_000), "old").total_tax == 187_200


def test_old_regime_rebate_under_5_lakh():
    assert compute_regime(Form16Data(gross_salary=550_000), "old").total_tax == 0


def test_old_regime_caps_deductions():
    r = compute_regime(Form16Data(gross_salary=2_000_000, deduction_80c=400_000, professional_tax=5_000), "old")
    assert r.deductions["80C"] == 150_000
    assert r.professional_tax == 2_500


def test_new_regime_ignores_old_only_deductions():
    r = compute_regime(Form16Data(gross_salary=1_600_000, deduction_80c=150_000, exempt_allowances=200_000), "new")
    assert r.total_deductions == 0 and r.exempt_allowances == 0


def test_senior_citizen_exemption():
    young = compute_regime(Form16Data(gross_salary=800_000), "old", age=30).total_tax
    senior = compute_regime(Form16Data(gross_salary=800_000), "old", age=65).total_tax
    assert senior < young


SAMPLE = Form16Data(gross_salary=1_450_000, exempt_allowances=120_000, professional_tax=2_400, other_income=8_000,
                    deduction_80c=150_000, deduction_80ccd_1b=50_000, deduction_80d=25_000, deduction_80tta=8_000,
                    tds=120_000)


def test_compare_and_refund():
    r = compare_regimes(SAMPLE)
    assert r["old"]["taxable_income"] == 1_052_600
    assert r["old"]["total_tax"] == 133_410
    assert r["new"]["taxable_income"] == 1_383_000
    assert r["new"]["total_tax"] == 90_950
    assert r["recommended_regime"] == "new"
    assert r["new"]["refund_or_payable"] == 120_000 - 90_950


def test_itr_draft():
    draft = build_itr1_draft(SAMPLE)
    assert draft["PersonalInfo"]["OptingNewTaxRegime"] is True
    assert draft["Refund"]["RefundDue"] == 29_050
    assert draft["IncomeDeductions"]["TotalIncome"] == 1_383_000
    assert not draft["eligibility_warnings"]
