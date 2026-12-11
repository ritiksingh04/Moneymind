from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CATEGORIES = [
    "Food & Dining",
    "Groceries",
    "Transport",
    "Shopping",
    "Bills & Utilities",
    "Rent",
    "Entertainment",
    "Health",
    "Education",
    "Travel",
    "Investments",
    "Insurance",
    "Other",
]
INCOME_CATEGORIES = ["Salary", "Freelance", "Interest", "Dividends", "Other Income"]


# ---------- auth ----------
class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    age: int | None = Field(default=None, ge=16, le=100)
    risk_profile: Literal["conservative", "moderate", "aggressive"] = "moderate"


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    age: int | None = Field(default=None, ge=16, le=100)
    risk_profile: Literal["conservative", "moderate", "aggressive"] | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    age: int | None
    risk_profile: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- transactions ----------
class TransactionCreate(BaseModel):
    kind: Literal["expense", "income"] = "expense"
    description: str = Field(min_length=1, max_length=255)
    amount: float = Field(gt=0)
    date: Date
    category: str | None = None  # leave empty to let the AI categorise it


class TransactionUpdate(BaseModel):
    description: str | None = Field(default=None, min_length=1, max_length=255)
    amount: float | None = Field(default=None, gt=0)
    date: Date | None = None
    category: str | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: str
    description: str
    amount: float
    category: str
    category_source: str
    category_confidence: float | None
    date: Date


class CategorizeRequest(BaseModel):
    description: str = Field(min_length=1, max_length=255)
    amount: float | None = None


class CategorizeResult(BaseModel):
    category: str
    confidence: float
    source: str
    alternatives: list[tuple[str, float]]


# ---------- investments ----------
AssetClass = Literal["equity", "debt", "gold", "cash", "real_estate"]


class HoldingCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    asset_class: AssetClass
    instrument: str = Field(default="other", max_length=30)
    units: float = Field(gt=0)
    buy_price: float = Field(ge=0)
    current_price: float = Field(ge=0)
    buy_date: Date | None = None


class HoldingUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    units: float | None = Field(default=None, gt=0)
    buy_price: float | None = Field(default=None, ge=0)
    current_price: float | None = Field(default=None, ge=0)


class HoldingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    asset_class: str
    instrument: str
    units: float
    buy_price: float
    current_price: float
    buy_date: Date | None
    invested: float = 0
    current_value: float = 0
    gain: float = 0
    gain_pct: float = 0


# ---------- tax ----------
class Form16Data(BaseModel):
    """Fields used by the tax engine. All amounts are annual, in rupees."""

    employee_name: str | None = None
    employee_pan: str | None = None
    employer_name: str | None = None
    employer_tan: str | None = None
    assessment_year: str | None = None
    gross_salary: float = 0
    exempt_allowances: float = 0  # HRA, LTA etc. under section 10
    professional_tax: float = 0
    other_income: float = 0  # interest etc. reported to the employer
    deduction_80c: float = 0
    deduction_80ccd_1b: float = 0
    deduction_80ccd_2: float = 0  # employer NPS contribution
    deduction_80d: float = 0
    deduction_80tta: float = 0
    home_loan_interest: float = 0  # section 24(b), self-occupied
    other_deductions: float = 0
    tds: float = 0


class TaxComputeRequest(Form16Data):
    pass
